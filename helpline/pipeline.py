"""PySpark medallion pipeline (bronze -> silver -> gold), written to run unchanged on Databricks or local Spark."""
from pyspark.sql import SparkSession, functions as F, Window

TZ = "America/Toronto"
RECONNECT_MIN = 30          # a new contact within 30 minutes of the last one = same conversation
ANSWER_TARGET_S = 300       # service target: answered within 5 minutes
SUPPRESS_BELOW = 10         # privacy: counts under 10 are suppressed in shared reports
PROVINCE_FIX = {"ontario": "ON", "on": "ON", "qc": "QC", "b.c.": "BC", "bc": "BC"}


def spark_session():
    return (SparkSession.builder.master("local[2]").appName("youth-helpline-analytics")
            .config("spark.ui.enabled", "false").config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "4").getOrCreate())


# ---------------- BRONZE: raw, as delivered ----------------
def bronze(spark, raw="data/raw"):
    contacts = spark.read.csv(f"{raw}/contacts.csv", header=True, inferSchema=True)
    crm = (spark.read.csv(f"{raw}/crm_monthly.csv", header=True)
           .withColumn("crm_conversations", F.col("crm_conversations").cast("int")))
    return contacts, crm


# ---------------- SILVER: clean, conformed, quality-checked ----------------
def silver(contacts):
    dq = {"raw_rows": contacts.count()}
    deduped = contacts.dropDuplicates(["contact_id"])
    dq["duplicates_removed"] = dq["raw_rows"] - deduped.count()
    tests = deduped.filter(F.col("youth_id").startswith("TEST"))
    dq["test_contacts_removed"] = tests.count()
    real = deduped.filter(~F.col("youth_id").startswith("TEST"))

    fix = F.create_map(*[F.lit(x) for kv in PROVINCE_FIX.items() for x in kv])
    p = F.lower(F.trim(F.col("province")))
    real = (real
            .withColumn("province_raw", F.col("province"))
            .withColumn("province", F.when(F.col("province").isNull() | (F.trim(F.col("province")) == ""), F.lit("Unknown"))
                        .otherwise(F.coalesce(fix[p], F.upper(F.trim(F.col("province"))))))
            .withColumn("started_utc", F.to_timestamp("started_at_utc", "yyyy-MM-dd'T'HH:mm:ss'Z'"))
            .withColumn("started_local", F.from_utc_timestamp("started_utc", TZ))
            .withColumn("month_utc", F.date_format("started_utc", "yyyy-MM"))
            .withColumn("month", F.date_format("started_local", "yyyy-MM")))
    dq["province_standardized"] = real.filter(F.col("province_raw").isNotNull() & (F.col("province_raw") != F.col("province"))
                                              & (F.col("province") != "Unknown")).count()
    dq["province_unknown"] = real.filter(F.col("province") == "Unknown").count()

    # Sessionize: contacts from the same youth within 30 minutes form one conversation
    w = Window.partitionBy("youth_id").orderBy("started_utc")
    gap = (F.col("started_utc").cast("long") - F.lag("started_utc").over(w).cast("long")) / 60
    real = real.withColumn("new_conv", F.when(gap.isNull() | (gap > RECONNECT_MIN), 1).otherwise(0))
    real = real.withColumn("conv_seq", F.sum("new_conv").over(w.rowsBetween(Window.unboundedPreceding, 0)))
    real = real.withColumn("conversation_id", F.concat_ws("-", "youth_id", "conv_seq"))
    dq["clean_contacts"] = real.count()
    return real, dq


def conversations(contacts):
    """One row per conversation: first contact's attributes, last contact's outcome, total time."""
    w = Window.partitionBy("conversation_id").orderBy("started_utc")
    ranked = contacts.withColumn("rn", F.row_number().over(w)).withColumn("rn_desc", F.row_number().over(
        Window.partitionBy("conversation_id").orderBy(F.col("started_utc").desc())))
    first = ranked.filter("rn = 1").select("conversation_id", "youth_id", "channel", "started_local", "month", "month_utc",
                                           "province", "language", "age_band", "topic",
                                           F.col("wait_seconds").alias("first_wait_seconds"))
    last = ranked.filter("rn_desc = 1").select("conversation_id", F.col("outcome").alias("final_outcome"))
    agg = contacts.groupBy("conversation_id").agg(F.count("*").alias("contacts"), F.sum("duration_min").alias("total_minutes"))
    return (first.join(last, "conversation_id").join(agg, "conversation_id")
            .withColumn("answered_5min", (F.col("first_wait_seconds") <= ANSWER_TARGET_S).cast("int"))
            .withColumn("completed", (F.col("final_outcome") == "completed").cast("int")))


# ---------------- GOLD: report-ready metrics ----------------
def monthly_kpis(conv, by=None):
    keys = ["month"] + ([by] if by else [])
    return (conv.groupBy(*keys).agg(
        F.count("*").alias("conversations"),
        F.countDistinct("youth_id").alias("unique_youth"),
        F.sum("contacts").alias("contacts"),
        F.percentile_approx("first_wait_seconds", 0.5).alias("median_wait_s"),
        F.round(100 * F.avg("answered_5min"), 1).alias("pct_answered_5min"),
        F.round(100 * F.avg("completed"), 1).alias("completion_rate_pct"),
        F.round(F.avg("total_minutes"), 1).alias("avg_minutes"))
        .orderBy(*keys))


def suppress_small_cells(df, cols):
    """Replace counts under the threshold with null (shown as '<10') before sharing outside the data team."""
    for c in cols:
        df = df.withColumn(c, F.when(F.col(c) < SUPPRESS_BELOW, F.lit(None)).otherwise(F.col(c)))
    return df


def reconciliation(clean, crm, conv, dq_tests_by_month):
    """Explain the gap between the CRM's past monthly totals and the new conversation metric, month by month."""
    utc = clean.groupBy("month_utc").agg(F.count("*").alias("contacts_utc_month")).withColumnRenamed("month_utc", "month")
    local = clean.groupBy("month").agg(F.count("*").alias("contacts_local_month"))
    convs = conv.groupBy("month").agg(F.count("*").alias("conversations"))
    crm_m = crm.groupBy("month").agg(F.sum("crm_conversations").alias("crm_total"))
    r = (crm_m.join(dq_tests_by_month, "month", "left").fillna(0, ["test_contacts"])
         .join(utc, "month", "left").join(local, "month", "left").join(convs, "month", "left")
         .withColumn("timezone_shift", F.col("contacts_local_month") - F.col("contacts_utc_month"))
         .withColumn("reconnections_merged", F.col("contacts_local_month") - F.col("conversations"))
         .withColumn("bridge_check", F.col("crm_total") - F.col("test_contacts") + F.col("timezone_shift")
                     - F.col("reconnections_merged") - F.col("conversations"))
         .withColumn("variance_pct", F.round(100 * (F.col("conversations") - F.col("crm_total")) / F.col("crm_total"), 1)))
    return r.select("month", "crm_total", "test_contacts", "timezone_shift", "reconnections_merged", "conversations",
                    "variance_pct", "bridge_check").orderBy("month")
