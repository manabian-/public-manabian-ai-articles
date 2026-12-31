-- 実行環境のバージョンを確認する
SELECT current_version() AS engine;

-- 明細の日別と全期間の人数を調べる。日別は3、3、2で全期間は5人を見込む
WITH sales(d, id) AS (
    VALUES
        (DATE '2026-12-01', 1L), (DATE '2026-12-01', 2L),
        (DATE '2026-12-01', 2L), (DATE '2026-12-01', 32768L),
        (DATE '2026-12-02', 2L), (DATE '2026-12-02', 3L),
        (DATE '2026-12-02', 32769L), (DATE '2026-12-03', 1L),
        (DATE '2026-12-03', 32769L)
)
SELECT CAST(d AS STRING) AS day_key, COUNT(*) AS n, COUNT(DISTINCT id) AS people
FROM sales
GROUP BY ROLLUP(d)
ORDER BY day_key NULLS LAST;

-- バケットと位置を調べる。1と32769の位置は同じになる見込み
SELECT id, bitmap_bucket_number(id) AS bucket, bitmap_bit_position(id) AS pos
FROM VALUES (-1L), (0L), (1L), (2L), (3L), (32768L), (32769L), (NULL) AS ids(id)
ORDER BY id NULLS LAST;

-- 日付とバケットごとの人数とバイト数を調べる。各4096バイトを見込む
WITH sales(d, id) AS (
    VALUES
        (DATE '2026-12-01', 1L), (DATE '2026-12-01', 2L),
        (DATE '2026-12-01', 2L), (DATE '2026-12-01', 32768L),
        (DATE '2026-12-02', 2L), (DATE '2026-12-02', 3L),
        (DATE '2026-12-02', 32769L), (DATE '2026-12-03', 1L),
        (DATE '2026-12-03', 32769L)
),
daily AS (
    SELECT d, bitmap_bucket_number(id) AS bucket,
        bitmap_construct_agg(bitmap_bit_position(id)) AS bits
    FROM sales
    WHERE id IS NOT NULL
    GROUP BY d, bitmap_bucket_number(id)
)
SELECT CAST(d AS STRING) AS day_key, bucket, bitmap_count(bits) AS people,
    octet_length(bits) AS nbytes
FROM daily
ORDER BY day_key, bucket;

-- 期間別の明細から正解を求める。1〜2日、2〜3日、1〜3日で5、4、5人を見込む
WITH sales(d, id) AS (
    VALUES
        (DATE '2026-12-01', 1L), (DATE '2026-12-01', 2L),
        (DATE '2026-12-01', 2L), (DATE '2026-12-01', 32768L),
        (DATE '2026-12-02', 2L), (DATE '2026-12-02', 3L),
        (DATE '2026-12-02', 32769L), (DATE '2026-12-03', 1L),
        (DATE '2026-12-03', 32769L)
),
periods(lo, hi) AS (VALUES (1, 2), (2, 3), (1, 3))
SELECT lo, hi, COUNT(DISTINCT id) AS people
FROM periods JOIN sales ON dayofmonth(d) BETWEEN lo AND hi
GROUP BY lo, hi
ORDER BY hi, lo DESC;

-- バケット内でORを取った後に足す。明細と同じ5、4、5人を見込む
WITH sales(d, id) AS (
    VALUES
        (DATE '2026-12-01', 1L), (DATE '2026-12-01', 2L),
        (DATE '2026-12-01', 2L), (DATE '2026-12-01', 32768L),
        (DATE '2026-12-02', 2L), (DATE '2026-12-02', 3L),
        (DATE '2026-12-02', 32769L), (DATE '2026-12-03', 1L),
        (DATE '2026-12-03', 32769L)
),
daily AS (
    SELECT d, bitmap_bucket_number(id) AS bucket,
        bitmap_construct_agg(bitmap_bit_position(id)) AS bits
    FROM sales
    WHERE id IS NOT NULL
    GROUP BY d, bitmap_bucket_number(id)
),
periods(lo, hi) AS (VALUES (1, 2), (2, 3), (1, 3)),
merged AS (
    SELECT lo, hi, bucket, bitmap_or_agg(bits) AS bits
    -- 入力は単一年月に限定
    FROM periods JOIN daily ON dayofmonth(d) BETWEEN lo AND hi
    GROUP BY lo, hi, bucket
)
SELECT lo, hi, SUM(bitmap_count(bits)) AS people
FROM merged
GROUP BY lo, hi
ORDER BY hi, lo DESC;

-- 誤集計の2通りを比較する。単純加算8人、バケット無視4人を見込む
WITH sales(d, id) AS (
    VALUES
        (DATE '2026-12-01', 1L), (DATE '2026-12-01', 2L),
        (DATE '2026-12-01', 2L), (DATE '2026-12-01', 32768L),
        (DATE '2026-12-02', 2L), (DATE '2026-12-02', 3L),
        (DATE '2026-12-02', 32769L), (DATE '2026-12-03', 1L),
        (DATE '2026-12-03', 32769L)
),
daily AS (
    SELECT d, bitmap_bucket_number(id) AS bucket,
        bitmap_construct_agg(bitmap_bit_position(id)) AS bits
    FROM sales
    WHERE id IS NOT NULL
    GROUP BY d, bitmap_bucket_number(id)
)
SELECT SUM(bitmap_count(bits)) AS added,
    bitmap_count(bitmap_or_agg(bits)) AS mixed
FROM daily;

-- 0、負数、NULL、重複を追加して比較する。追加後は7人、NULLだけなら0人を見込む
WITH sales(d, id) AS (
    VALUES
        (DATE '2026-12-01', 1L), (DATE '2026-12-01', 2L),
        (DATE '2026-12-01', 2L), (DATE '2026-12-01', 32768L),
        (DATE '2026-12-02', 2L), (DATE '2026-12-02', 3L),
        (DATE '2026-12-02', 32769L), (DATE '2026-12-03', 1L),
        (DATE '2026-12-03', 32769L)
),
expanded AS (
    SELECT 'mixed' AS sample, d, id FROM sales
    UNION ALL
    SELECT * FROM VALUES
        ('mixed', DATE '2026-12-01', 0L), ('mixed', DATE '2026-12-02', 0L),
        ('mixed', DATE '2026-12-01', -1L), ('mixed', DATE '2026-12-02', -1L),
        ('mixed', DATE '2026-12-03', NULL), ('missing', DATE '2026-12-01', NULL)
),
truth AS (
    SELECT sample, COUNT(DISTINCT id) AS baseline FROM expanded GROUP BY sample
),
daily AS (
    SELECT sample, d, bitmap_bucket_number(id) AS bucket,
        bitmap_construct_agg(bitmap_bit_position(id)) AS bits
    FROM expanded
    WHERE id IS NOT NULL
    GROUP BY sample, d, bitmap_bucket_number(id)
),
merged AS (
    SELECT sample, bucket, bitmap_or_agg(bits) AS bits
    FROM daily GROUP BY sample, bucket
)
SELECT sample, baseline, COALESCE(SUM(bitmap_count(bits)), 0) AS people
FROM truth LEFT JOIN merged USING (sample)
GROUP BY sample, baseline
ORDER BY sample;
