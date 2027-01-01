WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;

WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.daily_sales
    GROUP BY ds
), predicted AS (
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
)
SELECT *, COUNT(*) OVER () AS n_days,
    MIN(ds) OVER () AS first_day, MAX(ds) OVER () AS last_day,
    MIN(sales_forecast) OVER () AS min_sales, MAX(sales_forecast) OVER () AS max_sales
FROM predicted
ORDER BY ds;

WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-09', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;

WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.daily_sales
    GROUP BY ds
), predicted AS (
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-09', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
)
SELECT *, COUNT(*) OVER () AS n_days,
    MIN(ds) OVER () AS first_day, MAX(ds) OVER () AS last_day,
    MIN(sales_forecast) OVER () AS min_sales, MAX(sales_forecast) OVER () AS max_sales
FROM predicted
ORDER BY ds;
