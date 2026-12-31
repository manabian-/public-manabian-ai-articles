-- 前日と翌日の配分を重複秒数で検算する
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('D', TIMESTAMP_NTZ '2026-12-01 23:58:00', TIMESTAMP_NTZ '2026-12-02 00:03:00', 50.0D)
),
slots(t) AS (
    VALUES
        (TIMESTAMP_NTZ '2026-12-01 23:55:00'),
        (TIMESTAMP_NTZ '2026-12-02 00:00:00')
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
