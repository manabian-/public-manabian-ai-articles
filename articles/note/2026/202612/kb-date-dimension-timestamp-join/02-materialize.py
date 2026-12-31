# Databricks notebook source
# UTCの専用セッション・検証専用スキーマでのみ実行する。
# CREATE が失敗した場合、既存のテーブルは削除しない。
table = "demo_sales_days"
# 実行環境とセッションのタイムゾーンを調べる（実行・表示用）
# 実行環境とセッションのタイムゾーンを調べる
sql = f"""SELECT current_timezone(), current_version().dbr_version, current_version().dbsql_version"""
print("environment", [list(r) for r in spark.sql(sql).collect()])
# 売上日と整数キーを先に計算してDeltaに書き込む（実行・表示用）
# 売上日と整数キーを先に計算してDeltaに書き込む
spark.sql(f"""CREATE TABLE {table} USING DELTA AS WITH raw(id, sales_timestamp, amount) AS (
        VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
               (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
               (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
               (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
               (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
               (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
               (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
    )
    SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
        year(sales_timestamp)*10000 + month(sales_timestamp)*100
            + day(sales_timestamp) AS date_key
    FROM raw""").collect()
try:
    # 保存した日付とキーを確認する（実行・表示用）
    # 保存した日付とキーを確認する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT id, CAST(sales_timestamp AS STRING), amount, CAST(sales_date AS STRING), date_key FROM f ORDER BY id"""
    print("input_rows", [list(r) for r in spark.sql(sql).collect()])

    # 時刻と日付を直接比較する（実行・表示用）
    # 時刻と日付を直接比較する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_timestamp = d.calendar_date
        ORDER BY f.id, d.date_key"""
    print("A", [list(r) for r in spark.sql(sql).collect()])

    # 時刻を日付に変換する（実行・表示用）
    # 時刻を日付に変換する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON CAST(f.sales_timestamp AS DATE) = d.calendar_date
        ORDER BY f.id, d.date_key"""
    print("B", [list(r) for r in spark.sql(sql).collect()])

    # TO_DATEで比較する（実行・表示用）
    # TO_DATEで比較する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON TO_DATE(f.sales_timestamp) = d.calendar_date
        ORDER BY f.id, d.date_key"""
    print("C", [list(r) for r in spark.sql(sql).collect()])

    # 半開区間を使う（実行・表示用）
    # 半開区間を使う
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_timestamp >= d.calendar_date
            AND f.sales_timestamp < d.calendar_date + INTERVAL 1 DAY
        ORDER BY f.id, d.date_key"""
    print("D", [list(r) for r in spark.sql(sql).collect()])

    # 売上日で結合する（実行・表示用）
    # 売上日で結合する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_date = d.calendar_date
        ORDER BY f.id, d.date_key"""
    print("E", [list(r) for r in spark.sql(sql).collect()])

    # 整数キーで結合する（実行・表示用）
    # 整数キーで結合する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.date_key = d.date_key
        ORDER BY f.id, d.date_key"""
    print("F", [list(r) for r in spark.sql(sql).collect()])

    # 両端を含める（実行・表示用）
    # 両端を含める
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_timestamp BETWEEN d.calendar_date AND d.calendar_date + INTERVAL 1 DAY
        ORDER BY f.id, d.date_key"""
    print("inclusive", [list(r) for r in spark.sql(sql).collect()])

    # 売上のない日も表示する（実行・表示用）
    # 売上のない日も表示する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT d.date_key, COUNT(f.id), COALESCE(SUM(f.amount), 0)
        FROM d LEFT JOIN f ON f.sales_date = d.calendar_date
        GROUP BY d.date_key ORDER BY d.date_key"""
    print("daily", [list(r) for r in spark.sql(sql).collect()])

    # 初日を二重に登録する（実行・表示用）
    # 初日を二重に登録する
    sql = f"""WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN (SELECT * FROM d UNION ALL SELECT * FROM d WHERE date_key=20261201) d ON f.sales_date = d.calendar_date
        ORDER BY f.id, d.date_key"""
    print("duplicate", [list(r) for r in spark.sql(sql).collect()])

    # UTCの瞬間から東京の時刻と業務日を求める（実行・表示用）
    # UTCの瞬間から東京の時刻と業務日を求める
    sql = f"""WITH inst(ts) AS (
            VALUES (TIMESTAMP '2026-12-01 14:59:59Z'),
                   (TIMESTAMP '2026-12-01 15:00:00Z')
        ), local_times AS (
            SELECT ts, from_utc_timestamp(ts, 'Asia/Tokyo') AS jst FROM inst
        )
        SELECT current_timezone(), CAST(ts AS STRING), CAST(to_date(ts) AS STRING),
            CAST(jst AS STRING), CAST(to_date(jst) AS STRING)
        FROM local_times ORDER BY ts"""
    print("boundary", [list(r) for r in spark.sql(sql).collect()])

    # Aの結合計画を見る（実行・表示用）
    # Aの結合計画を見る
    sql = f"""EXPLAIN FORMATTED
        WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_timestamp = d.calendar_date"""
    print("plan_A", [list(r) for r in spark.sql(sql).collect()])

    # Bの結合計画を見る（実行・表示用）
    # Bの結合計画を見る
    sql = f"""EXPLAIN FORMATTED
        WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON CAST(f.sales_timestamp AS DATE) = d.calendar_date"""
    print("plan_B", [list(r) for r in spark.sql(sql).collect()])

    # Dの結合計画を見る（実行・表示用）
    # Dの結合計画を見る
    sql = f"""EXPLAIN FORMATTED
        WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_timestamp >= d.calendar_date
            AND f.sales_timestamp < d.calendar_date + INTERVAL 1 DAY"""
    print("plan_D", [list(r) for r in spark.sql(sql).collect()])

    # Eの結合計画を見る（実行・表示用）
    # Eの結合計画を見る
    sql = f"""EXPLAIN FORMATTED
        WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_date = d.calendar_date"""
    print("plan_E", [list(r) for r in spark.sql(sql).collect()])

    # Fの結合計画を見る（実行・表示用）
    # Fの結合計画を見る
    sql = f"""EXPLAIN FORMATTED
        WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.date_key = d.date_key"""
    print("plan_F", [list(r) for r in spark.sql(sql).collect()])

    # DATEがどの型に変換されるか調べる（実行・表示用）
    # DATEがどの型に変換されるか調べる
    sql = f"""EXPLAIN EXTENDED
        WITH d(date_key, calendar_date) AS (
            VALUES (20261201, DATE '2026-12-01'),
                   (20261202, DATE '2026-12-02'),
                   (20261203, DATE '2026-12-03')
        ), f AS (SELECT * FROM {table})
        SELECT f.id, d.date_key, f.amount
        FROM f LEFT JOIN d ON f.sales_timestamp = d.calendar_date"""
    print("cast_plan", [list(r) for r in spark.sql(sql).collect()])
finally:
    spark.sql(f"DROP TABLE {table}")
