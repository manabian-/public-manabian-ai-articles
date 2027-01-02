-- 検証用の空スキーマで mv_sales が未使用のときだけ、1文ずつ実行。CREATE 失敗時は中止。
SELECT current_version().dbsql_version;

CREATE VIEW mv_sales
WITH METRICS
LANGUAGE YAML AS $$
version: 1.1
source: |
    SELECT * FROM VALUES
        (1, 'East', 100),
        (2, 'East', 200),
        (3, 'West', 300)
    AS sales(sales_id, region, amount)
dimensions:
    - name: sales_id
      expr: sales_id
    - name: region
      expr: region
    - name: amount
      expr: amount
measures:
    - name: total_sales
      expr: SUM(amount)
$$;

SELECT MEASURE(total_sales) FROM mv_sales;

SELECT region, MEASURE(total_sales)
FROM mv_sales
GROUP BY region ORDER BY region;

-- CTE 外側での評価（各文 42K0E を観測）

-- 投影 1
WITH t AS (
    SELECT region, amount, total_sales
    FROM mv_sales
)
SELECT MEASURE(total_sales)
FROM t;
WITH t AS (
    SELECT region, amount, total_sales
    FROM mv_sales
)
SELECT region, MEASURE(total_sales)
FROM t
GROUP BY region ORDER BY region;

-- 投影 2
WITH t AS (
    SELECT region, amount, total_sales, 999 AS dummy
    FROM mv_sales
)
SELECT MEASURE(total_sales)
FROM t;
WITH t AS (
    SELECT region, amount, total_sales, 999 AS dummy
    FROM mv_sales
)
SELECT region, MEASURE(total_sales)
FROM t
GROUP BY region ORDER BY region;

-- 投影 3
WITH t AS (
    SELECT region, amount, total_sales, 999 AS amount
    FROM mv_sales
)
SELECT MEASURE(total_sales)
FROM t;
WITH t AS (
    SELECT region, amount, total_sales, 999 AS amount
    FROM mv_sales
)
SELECT region, MEASURE(total_sales)
FROM t
GROUP BY region ORDER BY region;

-- 投影 4
WITH t AS (
    SELECT region, total_sales
    FROM mv_sales
)
SELECT MEASURE(total_sales)
FROM t;
WITH t AS (
    SELECT region, total_sales
    FROM mv_sales
)
SELECT region, MEASURE(total_sales)
FROM t
GROUP BY region ORDER BY region;

-- 投影 5
WITH t AS (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
)
SELECT MEASURE(total_sales)
FROM t;
WITH t AS (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
)
SELECT region, MEASURE(total_sales)
FROM t
GROUP BY region ORDER BY region;

-- 派生テーブル（3・4 番目の投影はエラーを観測）

-- 投影 1
SELECT MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 2
SELECT MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS dummy
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS dummy
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 3
SELECT MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS amount
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS amount
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 4
SELECT MEASURE(total_sales)
FROM (
    SELECT region, total_sales
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, total_sales
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 5
SELECT MEASURE(total_sales)
FROM (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- source 修飾（各投影で 600、300、300）
DROP VIEW mv_sales;
CREATE VIEW mv_sales
WITH METRICS
LANGUAGE YAML AS $$
version: 1.1
source: |
    SELECT * FROM VALUES
        (1, 'East', 100),
        (2, 'East', 200),
        (3, 'West', 300)
    AS sales(sales_id, region, amount)
dimensions:
    - name: sales_id
      expr: sales_id
    - name: region
      expr: region
    - name: amount
      expr: amount
measures:
    - name: total_sales
      expr: SUM(source.amount)
$$;

-- 投影 1
SELECT MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 2
SELECT MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS dummy
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS dummy
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 3
SELECT MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS amount
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, amount, total_sales, 999 AS amount
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 4
SELECT MEASURE(total_sales)
FROM (
    SELECT region, total_sales
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, total_sales
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 投影 5
SELECT MEASURE(total_sales)
FROM (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
) t;
SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
) t
GROUP BY region ORDER BY region;

-- 元の定義に戻し、集計後に参照
DROP VIEW mv_sales;

CREATE VIEW mv_sales
WITH METRICS
LANGUAGE YAML AS $$
version: 1.1
source: |
    SELECT * FROM VALUES
        (1, 'East', 100),
        (2, 'East', 200),
        (3, 'West', 300)
    AS sales(sales_id, region, amount)
dimensions:
    - name: sales_id
      expr: sales_id
    - name: region
      expr: region
    - name: amount
      expr: amount
measures:
    - name: total_sales
      expr: SUM(amount)
$$;

WITH t AS (
    SELECT MEASURE(total_sales) AS sales, 999 AS amount
    FROM mv_sales
)
SELECT * FROM t;

WITH t AS (
    SELECT region, MEASURE(total_sales) AS sales, 999 AS amount
    FROM mv_sales
    GROUP BY region
)
SELECT * FROM t ORDER BY region;

DROP VIEW mv_sales;
