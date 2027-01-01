-- 新規の検証用カタログを使用。同名のものがあれば中止し、全ファイルのカタログ名を変更してください。
CREATE CATALOG demo_predictive;
CREATE SCHEMA demo_predictive.scenario;
CREATE VIEW demo_predictive.scenario.daily_sales
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: |
    SELECT date_add(DATE '2026-01-01', int(id)) AS ds,
        100.0 + id + 10 * sin(2 * pi() * id / 7) AS sales
    FROM range(84)
dimensions:
  - name: ds
    expr: ds
measures:
  - name: sales
    expr: SUM(sales)
$$;
CREATE VIEW demo_predictive.scenario.region_sales
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: |
    SELECT if(id % 2 = 0, 'A', 'B') AS region, id >= 200 AS after_flag,
        if(id >= 200 AND id % 2 = 0, 130, 100) AS sales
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
CREATE VIEW demo_predictive.scenario.regression_samples
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: |
    SELECT id, id AS x, 2 * id + 10 AS y FROM range(100)
    UNION ALL VALUES (100, 20, NULL), (101, 80, NULL)
dimensions:
  - name: id
    expr: id
  - name: x
    expr: x
measures:
  - name: y
    expr: MAX(y)
$$;
CREATE VIEW demo_predictive.scenario.class_samples
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: |
    SELECT id, id AS x, if(id < 50, 'low', 'high') AS label FROM range(100)
    UNION ALL VALUES (100, 20, NULL), (101, 80, NULL)
dimensions:
  - name: id
    expr: id
  - name: x
    expr: x
measures:
  - name: label
    expr: MAX(label)
$$;
