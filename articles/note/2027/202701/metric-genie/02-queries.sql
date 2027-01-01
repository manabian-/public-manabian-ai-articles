WITH observed AS (
    SELECT region, after_flag, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.region_sales
    GROUP BY region, after_flag
)
SELECT * FROM ai_top_drivers(
    input => TABLE(observed),
    metric => 'sales', is_test => 'after_flag',
    dimensions => array('region'), aggregation => 'sum'
);

WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-02', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;

WITH observed AS (
    SELECT id, x, MEASURE(y) AS y
    FROM demo_predictive.scenario.regression_samples
    GROUP BY id, x
)
SELECT id, x, y_prediction FROM ai_predict_value(
    input => TABLE(observed),
    target_col => 'y', feature_cols => array('x'), seed => 42
)
ORDER BY id;

WITH observed AS (
    SELECT id, x, MEASURE(label) AS label
    FROM demo_predictive.scenario.class_samples
    GROUP BY id, x
)
SELECT id, x, label_prediction, label_confidence FROM ai_predict_class(
    input => TABLE(observed),
    target_col => 'label', feature_cols => array('x'), seed => 42
)
ORDER BY id;
