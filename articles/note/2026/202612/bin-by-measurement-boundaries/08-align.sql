-- 基準を2分ずらしてAが3行に分かれるか確認する
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('A', TIMESTAMP_NTZ '2026-12-01 00:00:00', TIMESTAMP_NTZ '2026-12-01 00:10:00', 100.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    ALIGN TO TIMESTAMP_NTZ '2026-12-01 00:02:00'
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
