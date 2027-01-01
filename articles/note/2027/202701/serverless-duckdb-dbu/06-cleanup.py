# Databricks notebook source
user = spark.sql("SELECT current_user()").first()[0].replace("`", "``")
spark.sql(
    f"REVOKE EXTERNAL USE SCHEMA ON CATALOG demo_dbu_compare FROM `{user}`"
)
spark.sql("DROP TABLE IF EXISTS demo_dbu_compare.bench.probe")
spark.sql("DROP SCHEMA IF EXISTS demo_dbu_compare.bench RESTRICT")
spark.sql("DROP SCHEMA IF EXISTS demo_dbu_compare.default RESTRICT")
spark.sql("DROP CATALOG demo_dbu_compare RESTRICT")
dbutils.notebook.exit(
    str(spark.sql("SHOW CATALOGS LIKE 'demo_dbu_compare'").count())
)
