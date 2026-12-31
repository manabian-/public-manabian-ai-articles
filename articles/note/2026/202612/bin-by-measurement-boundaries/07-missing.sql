-- 終了が欠損した場合の追加列と消費量を調べる
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('N', TIMESTAMP_NTZ '2026-12-01 00:05:00', CAST(NULL AS TIMESTAMP_NTZ), 7.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
