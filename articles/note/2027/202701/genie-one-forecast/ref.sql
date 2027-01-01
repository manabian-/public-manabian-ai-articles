WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_forecast.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;