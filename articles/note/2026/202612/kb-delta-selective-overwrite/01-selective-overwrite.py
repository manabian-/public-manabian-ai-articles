# Databricks notebook source
# 未使用の専用カタログ名を選び、同名で並行実行しない。
# エラーで中断したら自分の検証専用領域を確認して末尾の削除処理を行う。
# 記事の操作で使う PySpark の関数を読み込む。
from pyspark.sql import functions as F

# ライブラリを読み込む
import json
from pyspark.errors import PySparkException

# カタログ名と専用スキーマを指定する
catalog = "demo_delta_selective_overwrite"
ns = f"{catalog}.sales"
print("engine", spark.sql("SELECT current_version()").first()[0])

# 名前が使用済みなら停止し、未使用時だけ専用領域を作成する（実行・表示用）
if spark.sql(f"SHOW CATALOGS LIKE '{catalog}'").collect():
    raise RuntimeError("専用名は使用中です")
spark.sql(f"CREATE CATALOG {catalog}")
spark.sql(f"CREATE SCHEMA {ns}")

# 合成売上と訂正データを用意する
initial = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 100),
    (2, DATE '2026-12-01', 200),
    (3, DATE '2026-12-02', 300),
    (4, DATE '2026-12-03', 400)
AS v(id, business_date, amount)"""
updates = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 150),
    (5, DATE '2026-12-01', 500)
AS v(id, business_date, amount)"""
empty = updates + " WHERE false"
predicate = "business_date = DATE '2026-12-01'"
null_initial = (
    "SELECT CAST(NULL AS INT) id, DATE '2026-12-01' business_date, 100 amount"
)
null_update = "SELECT CAST(NULL AS INT) id, DATE '2026-12-01' business_date, 150 amount"


# 全行をキーと金額の順で表示する
def show_sales(label, table):
    rows = spark.table(table).orderBy("id", "amount").collect()
    print("OBS", label, json.dumps([list(r) for r in rows], default=str))


# 追記用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_a"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
show_sales("a_initial", table)

# 追記で初回の結果を見る（実行・表示用）
spark.sql(f"INSERT INTO {table}  {updates}").collect()
show_sales("a_once", table)

# 追記で同じ入力を再送する（実行・表示用）
spark.sql(f"INSERT INTO {table}  {updates}").collect()
show_sales("a_twice", table)

# 追記で空入力を渡す（実行・表示用）
spark.sql(f"INSERT INTO {table}  {empty}").collect()
show_sales("a_empty", table)

# 日付条件用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_b"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
show_sales("b_initial", table)

# 日付条件で初回の結果を見る（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE WHERE {predicate} {updates}").collect()
show_sales("b_once", table)

# 日付条件で同じ入力を再送する（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE WHERE {predicate} {updates}").collect()
show_sales("b_twice", table)

# 日付条件で空入力を渡す（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE WHERE {predicate} {empty}").collect()
show_sales("b_empty", table)

# 日付列用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_c"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
show_sales("c_initial", table)

# 日付列で初回の結果を見る（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE USING (business_date) {updates}").collect()
show_sales("c_once", table)

# 日付列で同じ入力を再送する（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE USING (business_date) {updates}").collect()
show_sales("c_twice", table)

# 日付列で空入力を渡す（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE USING (business_date) {empty}").collect()
show_sales("c_empty", table)

# ID列用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_d"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
show_sales("d_initial", table)

# ID列で初回の結果を見る（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE USING (id) {updates}").collect()
show_sales("d_once", table)

# ID列で同じ入力を再送する（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE USING (id) {updates}").collect()
show_sales("d_twice", table)

# ID列で空入力を渡す（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE USING (id) {empty}").collect()
show_sales("d_empty", table)

# ID比較用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_e"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
show_sales("e_initial", table)

# ID比較で初回の結果を見る（実行・表示用）
spark.sql(
    f"INSERT INTO {table} AS t REPLACE ON (s.id = t.id) ({updates}) AS s"
).collect()
show_sales("e_once", table)

# ID比較で同じ入力を再送する（実行・表示用）
spark.sql(
    f"INSERT INTO {table} AS t REPLACE ON (s.id = t.id) ({updates}) AS s"
).collect()
show_sales("e_twice", table)

# ID比較で空入力を渡す（実行・表示用）
spark.sql(f"INSERT INTO {table} AS t REPLACE ON (s.id = t.id) ({empty}) AS s").collect()
show_sales("e_empty", table)

# Writerの日付条件用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_f"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
show_sales("f_initial", table)

# Writerの日付条件で初回の結果を見る（実行・表示用）
spark.sql(updates).write.mode("overwrite").option(
    "replaceWhere", predicate
).saveAsTable(table)
show_sales("f_once", table)

# Writerの日付条件で同じ入力を再送する（実行・表示用）
spark.sql(updates).write.mode("overwrite").option(
    "replaceWhere", predicate
).saveAsTable(table)
show_sales("f_twice", table)

# Writerの日付条件で空入力を渡す（実行・表示用）
spark.sql(empty).write.mode("overwrite").option("replaceWhere", predicate).saveAsTable(
    table
)
show_sales("f_empty", table)

# NULLをUSINGで照合用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_g"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {null_initial}")
show_sales("g_initial", table)

# NULLをUSINGで照合で初回の結果を見る（実行・表示用）
spark.sql(f"INSERT INTO {table} REPLACE USING (id) {null_update}").collect()
show_sales("g_once", table)

# NULLを等号で照合用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_h"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {null_initial}")
show_sales("h_initial", table)

# NULLを等号で照合で初回の結果を見る（実行・表示用）
spark.sql(
    f"INSERT INTO {table} AS t REPLACE ON (s.id = t.id) ({null_update}) AS s"
).collect()
show_sales("h_once", table)

# NULL安全等価用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_i"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {null_initial}")
show_sales("i_initial", table)

# NULL安全等価で初回の結果を見る（実行・表示用）
spark.sql(
    f"INSERT INTO {table} AS t REPLACE ON (s.id <=> t.id) ({null_update}) AS s"
).collect()
show_sales("i_once", table)

# 範囲外の日付用に独立したDeltaテーブルを作る（実行・表示用）
table = f"{ns}.sales_j"
spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
show_sales("j_initial", table)

# 範囲外の日付でエラーと直後の全行を見る（実行・表示用）
outside = updates + " UNION ALL SELECT 6, DATE '2026-12-02', 600"
try:
    spark.sql(f"INSERT INTO {table} REPLACE WHERE {predicate} {outside}").collect()
except PySparkException as exc:
    print("ERR", exc.getCondition(), exc.getSqlState())
    if (exc.getCondition() or "").split(".")[0] != "DELTA_REPLACE_WHERE_MISMATCH":
        raise
show_sales("j_outside", table)

# 専用カタログを削除して残存を確認する（実行・表示用）
spark.sql(f"DROP CATALOG {catalog} CASCADE")
print("remaining", spark.sql(f"SHOW CATALOGS LIKE '{catalog}'").collect())
