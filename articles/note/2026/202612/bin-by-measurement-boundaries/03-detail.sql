-- A と B の各2行と C の1行の比率と値を見る
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('A', TIMESTAMP_NTZ '2026-12-01 00:00:00', TIMESTAMP_NTZ '2026-12-01 00:10:00', 100.0D),
        ('B', TIMESTAMP_NTZ '2026-12-01 00:03:00', TIMESTAMP_NTZ '2026-12-01 00:08:00', 50.0D),
        ('C', TIMESTAMP_NTZ '2026-12-01 00:10:00', TIMESTAMP_NTZ '2026-12-01 00:15:00', 30.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
