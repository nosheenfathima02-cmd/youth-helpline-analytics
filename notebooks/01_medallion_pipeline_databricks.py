# Databricks notebook source
# MAGIC %md
# MAGIC # Youth Helpline Analytics: medallion pipeline
# MAGIC Bronze (raw) → Silver (clean, conformed, sessionized) → Gold (report-ready KPIs).
# MAGIC On Databricks, upload `data/raw/*.csv` to a Volume and set `RAW` below. Locally, run `python -m helpline.run`.

# COMMAND ----------

RAW = "/Volumes/main/helpline/raw"   # change to your Volume path
from helpline import pipeline as P

contacts, crm = P.bronze(spark, RAW)
contacts.write.mode("overwrite").saveAsTable("helpline.bronze_contacts")

# COMMAND ----------

clean, dq = P.silver(contacts)
clean.write.mode("overwrite").saveAsTable("helpline.silver_contacts")
display(dq)

# COMMAND ----------

conv = P.conversations(clean)
conv.write.mode("overwrite").saveAsTable("helpline.gold_conversations")
display(P.monthly_kpis(conv))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Reconciliation: past CRM totals vs the new conversation metric

# COMMAND ----------

from pyspark.sql import functions as F
tests = (contacts.dropDuplicates(["contact_id"]).filter(F.col("youth_id").startswith("TEST"))
         .withColumn("month", F.substring("started_at_utc", 1, 7)).groupBy("month").agg(F.count("*").alias("test_contacts")))
display(P.reconciliation(clean, crm, conv, tests))
