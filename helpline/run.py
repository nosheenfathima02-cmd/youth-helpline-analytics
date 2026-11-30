"""Run the full pipeline: python -m helpline.run [--generate]"""
import argparse, json
from pathlib import Path
from pyspark.sql import functions as F
from . import pipeline as P
from .generate import generate
from .report import dashboard, narrative


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--generate", action="store_true")
    a = ap.parse_args(argv)
    if a.generate:
        generate()
    out, pbi = Path("output"), Path("powerbi")
    out.mkdir(exist_ok=True); pbi.mkdir(exist_ok=True)

    spark = P.spark_session()
    spark.sparkContext.setLogLevel("ERROR")
    contacts, crm = P.bronze(spark)
    clean, dq = P.silver(contacts)
    conv = P.conversations(clean).cache()
    dq["conversations"] = conv.count()

    tests = (contacts.dropDuplicates(["contact_id"]).filter(F.col("youth_id").startswith("TEST"))
             .withColumn("month", F.substring("started_at_utc", 1, 7)).groupBy("month").agg(F.count("*").alias("test_contacts")))
    tables = {
        "kpis_monthly": P.monthly_kpis(conv),
        "kpis_by_channel": P.monthly_kpis(conv, "channel"),
        "kpis_by_age": P.monthly_kpis(conv, "age_band"),
        "conversations_by_province_suppressed": P.suppress_small_cells(
            conv.groupBy("month", "province").agg(F.count("*").alias("conversations")), ["conversations"]).orderBy("month", "province"),
        "topics_by_month": conv.groupBy("month", "topic").agg(F.count("*").alias("conversations")).orderBy("month", "topic"),
        "reconciliation_crm_vs_conversations": P.reconciliation(clean, crm, conv, tests),
    }
    pdf = {name: df.toPandas() for name, df in tables.items()}
    for name, df in pdf.items():
        df.to_csv(out / f"{name}.csv", index=False)

    # Power BI star schema (conversation grain, pseudonymous IDs only, no free text)
    fact = conv.select("conversation_id", F.date_format("started_local", "yyyyMMdd").cast("int").alias("date_key"),
                       F.hour("started_local").alias("hour_local"), "channel", "province", "language", "age_band", "topic",
                       "first_wait_seconds", "answered_5min", "completed", "contacts",
                       F.round("total_minutes", 1).alias("total_minutes")).toPandas()
    fact.to_csv(pbi / "fact_conversations.csv", index=False)
    dates = conv.select(F.to_date("started_local").alias("date")).distinct().toPandas()
    import pandas as pd
    dates["date"] = pd.to_datetime(dates["date"])
    dates = dates.sort_values("date")
    dim = pd.DataFrame({"date_key": dates["date"].dt.strftime("%Y%m%d").astype(int), "date": dates["date"].dt.date,
                        "month": dates["date"].dt.strftime("%Y-%m"), "month_name": dates["date"].dt.strftime("%b %Y"),
                        "quarter": "Q" + dates["date"].dt.quarter.astype(str), "weekday": dates["date"].dt.day_name(),
                        "school_year": dates["date"].apply(lambda d: f"{d.year}-{d.year+1}" if d.month >= 9 else f"{d.year-1}-{d.year}")})
    dim.to_csv(pbi / "dim_date.csv", index=False)

    rec = pdf["reconciliation_crm_vs_conversations"]
    dq["reconciliation_bridge_balances"] = bool((rec["bridge_check"] == 0).all())
    (out / "data_quality.json").write_text(json.dumps(dq, indent=2))
    narrative(pdf, dq, out / "monthly_insights.md")
    dashboard(pdf, dq, out / "dashboard.html")
    spark.stop()

    m = pdf["kpis_monthly"]
    print(json.dumps(dq, indent=1))
    print(m.to_string(index=False))
    print(rec.to_string(index=False))


if __name__ == "__main__":
    main()
