# Databricks notebook source
# MAGIC %md
# MAGIC FILE 型の基礎検証。環境バージョン 6 以降のサーバーレスノートブックで実行します。
# MAGIC デフォルトストレージを使用しない専用の空のスキーマを用意し、demo.lab と /Volumes/demo/lab/ を置き換えてください。
# MAGIC 実行後もボリュームとテーブルを残します。想定外のエラーは再送出します。

# COMMAND ----------


def check_error(statement, expected):
    try:
        spark.sql(statement).collect()
    except Exception as exc:
        if expected not in str(exc):
            raise
        print(expected)
    else:
        raise AssertionError(f"Expected {expected}")


# COMMAND ----------

print(spark.sql("""CREATE VOLUME demo.lab.samples""").collect())

# COMMAND ----------

dbutils.fs.put("/Volumes/demo/lab/samples/demo.txt", "file-123")

# COMMAND ----------

print(
    spark.sql("""SELECT
  typeof(file) AS dtype,
  file.size AS bytes,
  CAST(file AS STRING) AS txt
FROM read_files('/Volumes/demo/lab/samples/', format => 'file')""").collect()
)

# COMMAND ----------

check_error(
    """CREATE TABLE demo.lab.delta_plain (id INT, doc FILE) USING DELTA""",
    "FILE_TYPE_MISSING_QUALIFIER",
)

# COMMAND ----------

spark.sql("CREATE TABLE demo.lab.delta_control (id INT) USING DELTA")
spark.sql("INSERT INTO demo.lab.delta_control VALUES (1)")
print(spark.sql("SELECT id FROM demo.lab.delta_control").collect())

# COMMAND ----------

check_error(
    """CREATE TABLE demo.lab.iceberg_plain (id INT, doc FILE) USING ICEBERG""",
    "FILE_TYPE_MISSING_QUALIFIER",
)

# COMMAND ----------

spark.sql("CREATE TABLE demo.lab.iceberg_control (id INT) USING ICEBERG")
spark.sql("INSERT INTO demo.lab.iceberg_control VALUES (1)")
print(spark.sql("SELECT id FROM demo.lab.iceberg_control").collect())

# COMMAND ----------

print(
    spark.sql("""CREATE TABLE demo.lab.delta_external_ref
  (id INT, doc FILE EXTERNAL) USING DELTA""").collect()
)

# COMMAND ----------

print(
    spark.sql("""CREATE TABLE demo.lab.delta_managed
  (id INT, doc BLOB) USING DELTA""").collect()
)

# COMMAND ----------

print(
    spark.sql("""INSERT INTO demo.lab.delta_external_ref
SELECT 1, file FROM read_files('/Volumes/demo/lab/samples/', format => 'file')""").collect()
)

# COMMAND ----------

print(
    spark.sql("""INSERT INTO demo.lab.delta_managed
SELECT 1, file FROM read_files('/Volumes/demo/lab/samples/', format => 'file')""").collect()
)

# COMMAND ----------

print(spark.sql("""DESCRIBE TABLE demo.lab.delta_external_ref""").collect())

# COMMAND ----------

print(spark.sql("""DESCRIBE TABLE demo.lab.delta_managed""").collect())

# COMMAND ----------

print(
    spark.sql("""SELECT id, doc.size AS bytes, CAST(doc AS STRING) AS txt,
       doc.uri LIKE '%/samples/demo.txt' AS source_path
FROM demo.lab.delta_external_ref""").collect()
)

# COMMAND ----------

print(
    spark.sql("""SELECT id, doc.size AS bytes, CAST(doc AS STRING) AS txt,
       doc.uri LIKE '%/samples/demo.txt' AS source_path
FROM demo.lab.delta_managed""").collect()
)

# COMMAND ----------

print(
    spark.sql("""SELECT
  file.size AS ref_size,
  _metadata.file_size AS object_bytes,
  octet_length(CAST(file AS BINARY)) AS actual_bytes
FROM read_files('/Volumes/demo/lab/samples/', format => 'file')""").collect()
)

# COMMAND ----------

print(
    spark.sql("""CREATE TABLE demo.lab.delta_clips USING DELTA AS
SELECT file AS clip
FROM read_files('/Volumes/demo/lab/samples/', format => 'file')""").collect()
)

# COMMAND ----------

print(
    spark.sql("""SELECT
  typeof(clip) AS dtype,
  clip.size AS ref_size,
  octet_length(CAST(clip AS BINARY)) AS actual_bytes,
  CAST(clip AS STRING) AS txt
FROM demo.lab.delta_clips""").collect()
)

# COMMAND ----------

check_error(
    """CREATE TABLE demo.lab.iceberg_external_ref
  (id INT, doc FILE EXTERNAL) USING ICEBERG""",
    "FILE_TYPE_REQUIRES_DELTA_TABLE",
)

# COMMAND ----------

check_error(
    """CREATE TABLE demo.lab.iceberg_managed
  (id INT, doc BLOB) USING ICEBERG""",
    "FILE_TYPE_REQUIRES_DELTA_TABLE",
)

# COMMAND ----------

check_error(
    """CREATE TABLE demo.lab.iceberg_clips USING ICEBERG AS
SELECT file AS clip
FROM read_files('/Volumes/demo/lab/samples/', format => 'file')""",
    "FILE_TYPE_REQUIRES_DELTA_TABLE",
)
