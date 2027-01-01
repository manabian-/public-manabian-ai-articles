-- 1文ずつ実行。direct_ の4文はエラーの確認用。
-- cte_drivers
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

-- direct_drivers
SELECT * FROM ai_top_drivers(
    input => TABLE(demo_predictive.scenario.region_sales),
    metric => 'sales', is_test => 'after_flag',
    dimensions => array('region'), aggregation => 'sum'
);

-- inline_drivers
SELECT * FROM ai_top_drivers(
    input => TABLE(
        SELECT region, after_flag, MEASURE(sales) AS sales
        FROM demo_predictive.scenario.region_sales
        GROUP BY region, after_flag
    ),
    metric => 'sales', is_test => 'after_flag',
    dimensions => array('region'), aggregation => 'sum'
);

-- cte_forecast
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

-- direct_forecast
SELECT * FROM ai_forecast(
    TABLE(demo_predictive.scenario.daily_sales),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;

-- inline_forecast
SELECT * FROM ai_forecast(
    TABLE(
        SELECT ds, MEASURE(sales) AS sales
        FROM demo_predictive.scenario.daily_sales
        GROUP BY ds
    ),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;

-- cte_value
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

-- direct_value
SELECT id, x, y_prediction FROM ai_predict_value(
    input => TABLE(demo_predictive.scenario.regression_samples),
    target_col => 'y', feature_cols => array('x'), seed => 42
)
ORDER BY id;

-- inline_value
SELECT id, x, y_prediction FROM ai_predict_value(
    input => TABLE(
        SELECT id, x, MEASURE(y) AS y
        FROM demo_predictive.scenario.regression_samples
        GROUP BY id, x
    ),
    target_col => 'y', feature_cols => array('x'), seed => 42
)
ORDER BY id;

-- cte_class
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

-- direct_class
SELECT id, x, label_prediction, label_confidence FROM ai_predict_class(
    input => TABLE(demo_predictive.scenario.class_samples),
    target_col => 'label', feature_cols => array('x'), seed => 42
)
ORDER BY id;

-- inline_class
SELECT id, x, label_prediction, label_confidence FROM ai_predict_class(
    input => TABLE(
        SELECT id, x, MEASURE(label) AS label
        FROM demo_predictive.scenario.class_samples
        GROUP BY id, x
    ),
    target_col => 'label', feature_cols => array('x'), seed => 42
)
ORDER BY id;

-- create_skew
CREATE VIEW demo_predictive.scenario.skew_sales
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: |
    SELECT if(id % 4 < 3, 'A', 'B') AS region, id >= 200 AS after_flag,
        if(id >= 200 AND id % 4 < 3, 130, 100) AS sales
    FROM range(400)
dimensions:
  - name: region
    expr: region
  - name: after_flag
    expr: after_flag
measures:
  - name: sales
    expr: SUM(sales)
$$;

-- counts
WITH observed AS (
    SELECT if(id % 4 < 3, 'A', 'B') AS region, id >= 200 AS after_flag,
        if(id >= 200 AND id % 4 < 3, 130, 100) AS sales
    FROM range(400)
)
SELECT region, after_flag, count(*) AS n, sum(sales) AS sales
FROM observed GROUP BY ALL ORDER BY region, after_flag;

-- detail
WITH observed AS (
    SELECT if(id % 4 < 3, 'A', 'B') AS region, id >= 200 AS after_flag,
        if(id >= 200 AND id % 4 < 3, 130, 100) AS sales
    FROM range(400)
)
SELECT * FROM ai_top_drivers(
    input => TABLE(observed),
    metric => 'sales', is_test => 'after_flag',
    dimensions => array('region'), aggregation => 'sum'
);

-- grouped
WITH observed AS (
    SELECT region, after_flag, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.skew_sales
    GROUP BY region, after_flag
)
SELECT * FROM ai_top_drivers(
    input => TABLE(observed),
    metric => 'sales', is_test => 'after_flag',
    dimensions => array('region'), aggregation => 'sum'
);
