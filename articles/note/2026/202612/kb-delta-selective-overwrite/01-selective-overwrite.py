# Databricks notebook source
# 今回の実行セルから検証処理を抽出。ジョブ記録用の処理は省略。
# CREATE CATALOG 権限がある検証環境で実行する。
# 17個の表を新規スキーマに作成し、実行後も保持する。
from uuid import uuid4

catalog = "overwrite_demo_" + uuid4().hex
ns = f"{catalog}.sales"
spark.sql(f"CREATE CATALOG {catalog}")
spark.sql(f"CREATE SCHEMA {ns}")
observations = {}
print(ns)

# COMMAND ----------

# 初期4行と更新2行を用意する。更新には同日の id=2 がない
seed = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 100),
    (2, DATE '2026-12-01', 200),
    (3, DATE '2026-12-02', 300),
    (4, DATE '2026-12-03', 400)
    AS v(id, business_date, amount)"""
updates = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 150),
    (5, DATE '2026-12-01', 500)
    AS v(id, business_date, amount)"""
empty = updates + " WHERE FALSE"
predicate = "business_date = DATE '2026-12-01'"
updates_df = spark.sql(updates).orderBy("id")
display(updates_df)

# COMMAND ----------

# 全行を重複込みで読み、件数・合計・id=1 の件数とともに残す
def observe(label, table):
    df = spark.table(table).orderBy("id", "business_date", "amount")
    display(df)
    rows = df.collect()
    observations[label] = dict(
        count=len(rows),
        total=sum(r.amount for r in rows),
        id1=sum(r.id == 1 for r in rows),
        rows=[[r.id, str(r.business_date), r.amount] for r in rows],
    )

# COMMAND ----------

table = f"{ns}.test_a"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("a_init", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} {updates}""").collect()
observe("a1", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} {updates}""").collect()
observe("a2", table)

# COMMAND ----------

table = f"{ns}.test_a_empty"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("a_empty_init", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} {empty}""").collect()
observe("a_empty1", table)

# COMMAND ----------

table = f"{ns}.test_b"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("b_init", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} REPLACE WHERE {predicate} {updates}""").collect()
observe("b1", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} REPLACE WHERE {predicate} {updates}""").collect()
observe("b2", table)

# COMMAND ----------

table = f"{ns}.test_b_empty"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("b_empty_init", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} REPLACE WHERE {predicate} {empty}""").collect()
observe("b_empty1", table)

# COMMAND ----------

table = f"{ns}.test_c"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("c_init", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} REPLACE USING (business_date) {updates}"""
).collect()
observe("c1", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} REPLACE USING (business_date) {updates}"""
).collect()
observe("c2", table)

# COMMAND ----------

table = f"{ns}.test_c_empty"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("c_empty_init", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} REPLACE USING (business_date) {empty}"""
).collect()
observe("c_empty1", table)

# COMMAND ----------

table = f"{ns}.test_d"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("d_init", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} REPLACE USING (id) {updates}""").collect()
observe("d1", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} REPLACE USING (id) {updates}""").collect()
observe("d2", table)

# COMMAND ----------

table = f"{ns}.test_d_empty"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("d_empty_init", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} REPLACE USING (id) {empty}""").collect()
observe("d_empty1", table)

# COMMAND ----------

table = f"{ns}.test_e"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("e_init", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} AS t REPLACE ON t.id = s.id ({updates}) AS s"""
).collect()
observe("e1", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} AS t REPLACE ON t.id = s.id ({updates}) AS s"""
).collect()
observe("e2", table)

# COMMAND ----------

table = f"{ns}.test_e_empty"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("e_empty_init", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} AS t REPLACE ON t.id = s.id ({empty}) AS s"""
).collect()
observe("e_empty1", table)

# COMMAND ----------

table = f"{ns}.test_f"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("f_init", table)

# COMMAND ----------

(
    spark.sql(updates)
    .write.format("delta")
    .mode("overwrite")
    .option("replaceWhere", predicate)
    .saveAsTable(table)
)
observe("f1", table)

# COMMAND ----------

(
    spark.sql(updates)
    .write.format("delta")
    .mode("overwrite")
    .option("replaceWhere", predicate)
    .saveAsTable(table)
)
observe("f2", table)

# COMMAND ----------

table = f"{ns}.test_f_empty"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("f_empty_init", table)

# COMMAND ----------

(
    spark.sql(empty)
    .write.format("delta")
    .mode("overwrite")
    .option("replaceWhere", predicate)
    .saveAsTable(table)
)
observe("f_empty1", table)

# COMMAND ----------

table = f"{ns}.test_outside"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
observe("before", table)
observations["v_before"] = (
    spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first().version
)
print(observations["v_before"])

# COMMAND ----------

bad = updates + " UNION ALL SELECT 6, DATE '2026-12-02', 600"
try:
    spark.sql(f"INSERT INTO {table} REPLACE WHERE {predicate} {bad}").collect()
except Exception as exc:
    if "DELTA_REPLACE_WHERE_MISMATCH" not in str(
        exc
    ) and "DELTA_VIOLATE_CONSTRAINT_WITH_VALUES" not in str(exc):
        raise
    observations["error"] = str(exc)[:500]
    print(observations["error"])

# COMMAND ----------

observe("after", table)
observations["v_after"] = (
    spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first().version
)
print(observations["v_after"])

# COMMAND ----------

# NULL の id を INT にそろえ、同日の100を150に更新する
old_null = (
    "SELECT CAST(NULL AS INT) AS id, DATE '2026-12-01' AS business_date, 100 AS amount"
)
new_null = (
    "SELECT CAST(NULL AS INT) AS id, DATE '2026-12-01' AS business_date, 150 AS amount"
)

# COMMAND ----------

table = f"{ns}.test_using"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {old_null}")
observe("using_init", table)

# COMMAND ----------

spark.sql(f"""INSERT INTO {table} REPLACE USING (id) {new_null}""").collect()
observe("using", table)

# COMMAND ----------

table = f"{ns}.test_eq"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {old_null}")
observe("eq_init", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} AS t REPLACE ON t.id = s.id ({new_null}) AS s"""
).collect()
observe("eq", table)

# COMMAND ----------

table = f"{ns}.test_safe"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {old_null}")
observe("safe_init", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} AS t REPLACE ON t.id <=> s.id ({new_null}) AS s"""
).collect()
observe("safe", table)

# COMMAND ----------

table = f"{ns}.test_compound"
spark.sql(
    f"CREATE TABLE {table} USING DELTA AS {old_null} UNION ALL SELECT CAST(NULL AS INT), DATE '2026-12-03', 400"
)
observe("compound_init", table)

# COMMAND ----------

spark.sql(
    f"""INSERT INTO {table} AS t REPLACE ON t.id <=> s.id AND t.business_date <=> s.business_date ({new_null}) AS s"""
).collect()
observe("compound", table)
