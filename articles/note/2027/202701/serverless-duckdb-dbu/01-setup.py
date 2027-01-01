# Databricks notebook source
# このカタログは今回の比較専用。既存オブジェクトの再利用は行わない。
user = spark.sql("SELECT current_user()").first()[0].replace("`", "``")
spark.sql("CREATE CATALOG demo_dbu_compare")
spark.sql("CREATE SCHEMA demo_dbu_compare.bench")
spark.sql(
    "CREATE TABLE demo_dbu_compare.bench.probe USING ICEBERG AS SELECT id FROM range(1000000)"
)
spark.sql(
    f"GRANT EXTERNAL USE SCHEMA ON CATALOG demo_dbu_compare TO `{user}`"
)
dbutils.notebook.exit("prepared")
