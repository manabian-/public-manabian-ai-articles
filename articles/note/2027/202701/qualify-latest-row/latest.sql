WITH events(customer_id, updated_at, event_id, status) AS (
    VALUES
        ('A', TIMESTAMP '2026-12-01 10:00:00', 1, 'active'),
        ('A', TIMESTAMP '2026-12-01 11:00:00', 2, 'inactive'),
        ('A', TIMESTAMP '2026-12-01 11:00:00', 3, 'active'),
        ('B', TIMESTAMP '2026-12-01 09:00:00', 4, 'active'),
        ('B', TIMESTAMP '2026-12-01 12:00:00', 5, 'inactive')
),
latest AS (
    SELECT customer_id, MAX(updated_at) AS updated_at
    FROM events
    GROUP BY customer_id
)
SELECT 'max_join' AS method, e.*
FROM events e JOIN latest l
    ON e.customer_id = l.customer_id AND e.updated_at = l.updated_at
UNION ALL
SELECT 'rn_time', * FROM events
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id ORDER BY updated_at DESC
) = 1
UNION ALL
SELECT 'rn_id', * FROM events
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id ORDER BY updated_at DESC, event_id DESC
) = 1
UNION ALL
SELECT 'rank_time', * FROM events
QUALIFY RANK() OVER (
    PARTITION BY customer_id ORDER BY updated_at DESC
) = 1
ORDER BY method, customer_id, event_id;
