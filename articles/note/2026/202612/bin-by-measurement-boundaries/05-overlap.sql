-- 区間と枠の重複秒数から行ごとの按分値を求める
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
SELECT
    id, t,
    amount * timestampdiff(
        SECOND,
        greatest(start_ts, t),
        least(end_ts, t + INTERVAL '5' MINUTE)
    ) / timestampdiff(SECOND, start_ts, end_ts) AS allocated
FROM readings JOIN slots
    ON start_ts < t + INTERVAL '5' MINUTE AND end_ts > t
ORDER BY t, id;
