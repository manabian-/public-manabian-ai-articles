WITH inputs AS (
    SELECT CAST(v AS DECIMAL(12,4)) AS x
    FROM VALUES
        (1234.5678), (-1234.5678), (0), (NULL), (-0.0099),
        (-1.2310), (-1.2300), (-1.2350)
    AS sample(v)
), results AS (
    SELECT x,
        truncate(x, 2) AS t2,
        truncate(x, 0) AS t0,
        truncate(x, -2) AS tm2,
        round(x, 2) AS r2,
        floor(x * 100) / 100 AS f2,
        floor(x, 2) AS direct2
    FROM inputs
)
SELECT x, t2, t0, tm2, r2, f2, direct2,
    typeof(x), typeof(t2), typeof(t0),
    typeof(tm2), typeof(r2), typeof(f2), typeof(direct2)
FROM results
ORDER BY x DESC NULLS LAST;
