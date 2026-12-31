-- 開始時刻だけを集計し空の枠を0で埋める
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('A', TIMESTAMP_NTZ '2026-12-01 00:00:00', TIMESTAMP_NTZ '2026-12-01 00:10:00', 100.0D),
        ('B', TIMESTAMP_NTZ '2026-12-01 00:03:00', TIMESTAMP_NTZ '2026-12-01 00:08:00', 50.0D),
        ('C', TIMESTAMP_NTZ '2026-12-01 00:10:00', TIMESTAMP_NTZ '2026-12-01 00:15:00', 30.0D)
),
slots(t) AS (
    VALUES
        (TIMESTAMP_NTZ '2026-12-01 00:00:00'),
        (TIMESTAMP_NTZ '2026-12-01 00:05:00'),
        (TIMESTAMP_NTZ '2026-12-01 00:10:00')
)
SELECT t, coalesce(sum(amount), 0.0D) AS total
FROM slots LEFT JOIN readings
    ON start_ts >= t AND start_ts < t + INTERVAL '5' MINUTE
GROUP BY t
ORDER BY t;
