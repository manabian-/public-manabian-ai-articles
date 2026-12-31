-- UTCセッションで実行。environment で UTC または Etc/UTC を確認する。

-- environment  実行環境とセッションのタイムゾーンを調べる
SELECT current_timezone(), current_version().dbr_version, current_version().dbsql_version;

-- input_rows  保存した日付とキーを確認する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT id, CAST(sales_timestamp AS STRING), amount, CAST(sales_date AS STRING), date_key FROM f ORDER BY id;

-- A  時刻と日付を直接比較する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp = d.calendar_date
ORDER BY f.id, d.date_key;

-- B  時刻を日付に変換する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON CAST(f.sales_timestamp AS DATE) = d.calendar_date
ORDER BY f.id, d.date_key;

-- C  TO_DATEで比較する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON TO_DATE(f.sales_timestamp) = d.calendar_date
ORDER BY f.id, d.date_key;

-- D  半開区間を使う
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp >= d.calendar_date
    AND f.sales_timestamp < d.calendar_date + INTERVAL 1 DAY
ORDER BY f.id, d.date_key;

-- E  売上日で結合する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_date = d.calendar_date
ORDER BY f.id, d.date_key;

-- F  整数キーで結合する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.date_key = d.date_key
ORDER BY f.id, d.date_key;

-- inclusive  両端を含める
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp BETWEEN d.calendar_date AND d.calendar_date + INTERVAL 1 DAY
ORDER BY f.id, d.date_key;

-- daily  売上のない日も表示する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT d.date_key, COUNT(f.id), COALESCE(SUM(f.amount), 0)
FROM d LEFT JOIN f ON f.sales_date = d.calendar_date
GROUP BY d.date_key ORDER BY d.date_key;

-- duplicate  初日を二重に登録する
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN (SELECT * FROM d UNION ALL SELECT * FROM d WHERE date_key=20261201) d ON f.sales_date = d.calendar_date
ORDER BY f.id, d.date_key;

-- boundary  UTCの瞬間から東京の時刻と業務日を求める
WITH inst(ts) AS (
    VALUES (TIMESTAMP '2026-12-01 14:59:59Z'),
           (TIMESTAMP '2026-12-01 15:00:00Z')
), local_times AS (
    SELECT ts, from_utc_timestamp(ts, 'Asia/Tokyo') AS jst FROM inst
)
SELECT current_timezone(), CAST(ts AS STRING), CAST(to_date(ts) AS STRING),
    CAST(jst AS STRING), CAST(to_date(jst) AS STRING)
FROM local_times ORDER BY ts;

-- plan_A  Aの結合計画を見る
EXPLAIN FORMATTED
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp = d.calendar_date;

-- plan_B  Bの結合計画を見る
EXPLAIN FORMATTED
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON CAST(f.sales_timestamp AS DATE) = d.calendar_date;

-- plan_D  Dの結合計画を見る
EXPLAIN FORMATTED
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp >= d.calendar_date
    AND f.sales_timestamp < d.calendar_date + INTERVAL 1 DAY;

-- plan_E  Eの結合計画を見る
EXPLAIN FORMATTED
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_date = d.calendar_date;

-- plan_F  Fの結合計画を見る
EXPLAIN FORMATTED
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.date_key = d.date_key;

-- cast_plan  DATEがどの型に変換されるか調べる
EXPLAIN EXTENDED
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp = d.calendar_date;

-- midnight_ts
WITH events(id, ts) AS (
    VALUES (1, TIMESTAMP '2026-12-01 00:00:00Z'),
           (2, TIMESTAMP '2026-12-01 15:00:00Z')
)
SELECT id, ts = DATE '2026-12-01', to_date(ts) = DATE '2026-12-01',
    to_date(from_utc_timestamp(ts, 'Asia/Tokyo')) = DATE '2026-12-01'
FROM events ORDER BY id;

-- timestamp_join
WITH d(dt) AS (
    VALUES (DATE '2026-12-01'), (DATE '2026-12-02')
), e(id, ts) AS (
    VALUES (1, TIMESTAMP '2026-12-01 14:59:59Z'),
           (2, TIMESTAMP '2026-12-01 15:00:00Z')
)
SELECT e.id, a.dt AS direct_match, b.dt AS utc_day, j.dt AS tokyo_day
FROM e
LEFT JOIN d a ON e.ts = a.dt
LEFT JOIN d b ON to_date(e.ts) = b.dt
LEFT JOIN d j ON to_date(from_utc_timestamp(e.ts, 'Asia/Tokyo')) = j.dt
ORDER BY e.id;
