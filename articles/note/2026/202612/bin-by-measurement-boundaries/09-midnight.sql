-- 日付をまたいだ計測の帰属を調べる
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('D', TIMESTAMP_NTZ '2026-12-01 23:58:00', TIMESTAMP_NTZ '2026-12-02 00:03:00', 50.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
