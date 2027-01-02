# Databricks notebook source
# 専用の空スキーマ名に置き換え、順に実行してください。
ns = "your_catalog.your_empty_schema"
df = spark.createDataFrame([(1, 2, 100)], ["CustomerID", "customerid", "Amount"])
print(df.columns, list(df.first()))

# COMMAND ----------

from pyspark.errors import AnalysisException

try:
    print(df.select("CustomerID").collect())
except AnalysisException as e:
    print(e.getErrorClass(), e.getSqlState(), str(e).splitlines()[0])

try:
    df.write.format("delta").saveAsTable(f"{ns}.original")
except AnalysisException as e:
    print(e.getErrorClass(), e.getSqlState(), str(e).splitlines()[0])

# COMMAND ----------

fixed = df.toDF("CustomerID", "customer_id_source", "Amount")
display(fixed)
fixed.write.format("delta").saveAsTable(f"{ns}.renamed")
saved = spark.table(f"{ns}.renamed")
print(saved.columns, [list(r) for r in saved.collect()])
display(saved)

# COMMAND ----------

nested = spark.sql(
    "SELECT named_struct('CustomerID',1,'customerid',2) AS customer,100 AS Amount"
)
print(nested.schema.simpleString(), nested.first())
try:
    nested.write.format("delta").saveAsTable(f"{ns}.nested")
except AnalysisException as e:
    print(e.getErrorClass(), e.getSqlState(), str(e).splitlines()[0])

# COMMAND ----------

print(
    [
        r.tableName
        for r in spark.sql(f"SHOW TABLES IN {ns}").collect()
        if not r.isTemporary
    ]
)

# COMMAND ----------

spark.sql(f"DROP TABLE {ns}.renamed")
