-- unset
WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_forecast.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1'
)
ORDER BY ds;

-- p95
WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_forecast.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.95
)
ORDER BY ds;

-- day90
WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_forecast.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9, frequency => 'day'
)
ORDER BY ds;