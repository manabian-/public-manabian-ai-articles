-- 枠別に集計し総量180と比較する
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('A', TIMESTAMP_NTZ '2026-12-01 00:00:00', TIMESTAMP_NTZ '2026-12-01 00:10:00', 100.0D),
        ('B', TIMESTAMP_NTZ '2026-12-01 00:03:00', TIMESTAMP_NTZ '2026-12-01 00:08:00', 50.0D),
        ('C', TIMESTAMP_NTZ '2026-12-01 00:10:00', TIMESTAMP_NTZ '2026-12-01 00:15:00', 30.0D)
)
SELECT bin_start, sum(amount) AS total, sum(sum(amount)) OVER () AS overall
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
GROUP BY bin_start
ORDER BY bin_start;
