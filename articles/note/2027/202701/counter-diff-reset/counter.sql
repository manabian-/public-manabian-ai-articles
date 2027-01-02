SELECT t, value,
    value - lag(value) OVER (ORDER BY t) AS simple_diff,
    value - lag(value) IGNORE NULLS OVER (ORDER BY t) AS skip_diff,
    counter_diff(value) OVER (ORDER BY t) AS delta
FROM VALUES
    (TIMESTAMP '2026-01-01 10:00:00', 10),
    (TIMESTAMP '2026-01-01 10:01:00', 15),
    (TIMESTAMP '2026-01-01 10:02:00', 2),
    (TIMESTAMP '2026-01-01 10:03:00', NULL),
    (TIMESTAMP '2026-01-01 10:04:00', 7)
AS samples(t, value)
ORDER BY t;

SELECT t, value, start_time,
    counter_diff(value) OVER (ORDER BY t) AS by_value,
    counter_diff(value, start_time) OVER (ORDER BY t) AS by_start
FROM VALUES
    (TIMESTAMP '2026-01-01 10:00:00', 10, TIMESTAMP '2026-01-01 09:00:00'),
    (TIMESTAMP '2026-01-01 10:01:00', 15, TIMESTAMP '2026-01-01 10:00:30'),
    (TIMESTAMP '2026-01-01 10:02:00', 17, TIMESTAMP '2026-01-01 10:00:30')
AS samples(t, value, start_time)
ORDER BY t;

SELECT counter_diff(value, start_time) OVER (ORDER BY t)
FROM VALUES
    (1, 10, TIMESTAMP '2026-01-01 09:00:00'),
    (2, -1, TIMESTAMP '2026-01-01 09:00:00')
AS samples(t, value, start_time);

SELECT counter_diff(value, start_time) OVER (ORDER BY t)
FROM VALUES
    (1, 10, TIMESTAMP '2026-01-01 09:00:00'),
    (2, 15, TIMESTAMP '2026-01-01 08:00:00')
AS samples(t, value, start_time);
