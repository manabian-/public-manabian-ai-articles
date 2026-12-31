-- 開始と終了を逆転しエラークラスを確認する
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('R', TIMESTAMP_NTZ '2026-12-01 00:10:00', TIMESTAMP_NTZ '2026-12-01 00:05:00', 7.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
