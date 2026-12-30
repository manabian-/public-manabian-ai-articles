-- 未使用のカタログ名に置換し、同名カタログがあれば中止してください。
-- east にのみ関係を登録。集計の参照値は末尾の SELECT で確認します。
select current_version(),current_timezone();

SHOW CATALOGS LIKE 'demo_genie_scd2';

CREATE CATALOG demo_genie_scd2;

CREATE SCHEMA demo_genie_scd2.data;

CREATE TABLE demo_genie_scd2.data.orders AS SELECT * FROM VALUES
    (1, 10, TIMESTAMP '2025-03-31 23:59:59.999999', 100),
    (2, 10, TIMESTAMP '2025-04-01 00:00:00', 200),
    (3, 10, TIMESTAMP '2025-04-01 00:00:00.000001', 300),
    (4, 10, TIMESTAMP '2024-12-31 23:59:59', 400),
    (5, 20, TIMESTAMP '2025-04-01 00:00:00', 500)
AS t(order_id, customer_id, order_ts, amount);

CREATE TABLE demo_genie_scd2.data.history AS SELECT * FROM VALUES
    (10, TIMESTAMP '2025-01-01', TIMESTAMP '2025-04-01', 'Silver'),
    (10, TIMESTAMP '2025-04-01', NULL, 'Gold'),
    (20, TIMESTAMP '2025-01-01', NULL, 'Bronze')
AS t(customer_id, valid_from, valid_to, tier);

SELECT o.order_id,h.tier,o.amount FROM demo_genie_scd2.data.orders o LEFT JOIN demo_genie_scd2.data.history h ON o.customer_id = h.customer_id
    AND o.order_ts >= h.valid_from
    AND (o.order_ts < h.valid_to OR h.valid_to IS NULL) ORDER BY 1;

CREATE SCHEMA demo_genie_scd2.east;

CREATE VIEW demo_genie_scd2.east.orders_mv
WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_genie_scd2.data.orders
dimensions:
  - name: order_id
    expr: order_id
  - name: customer_id
    expr: customer_id
  - name: order_ts
    expr: order_ts
measures:
  - name: sales
    expr: SUM(amount)
$$;

CREATE VIEW demo_genie_scd2.east.history_mv
WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_genie_scd2.data.history
dimensions:
  - name: customer_id
    expr: customer_id
  - name: valid_from
    expr: valid_from
  - name: valid_to
    expr: valid_to
  - name: tier
    expr: tier
measures:
  - name: versions
    expr: COUNT(*)
$$;

ALTER VIEW demo_genie_scd2.east.orders_mv ADD CONSTRAINT order_history
MANY TO ONE RELATIONSHIP TO demo_genie_scd2.east.history_mv AS h
ON orders_mv.customer_id = h.customer_id
    AND orders_mv.order_ts >= h.valid_from
    AND (orders_mv.order_ts < h.valid_to OR h.valid_to IS NULL);

DESCRIBE TABLE EXTENDED demo_genie_scd2.east.orders_mv;

CREATE SCHEMA demo_genie_scd2.west;

CREATE VIEW demo_genie_scd2.west.orders_mv
WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_genie_scd2.data.orders
dimensions:
  - name: order_id
    expr: order_id
  - name: customer_id
    expr: customer_id
  - name: order_ts
    expr: order_ts
measures:
  - name: sales
    expr: SUM(amount)
$$;

CREATE VIEW demo_genie_scd2.west.history_mv
WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_genie_scd2.data.history
dimensions:
  - name: customer_id
    expr: customer_id
  - name: valid_from
    expr: valid_from
  - name: valid_to
    expr: valid_to
  - name: tier
    expr: tier
measures:
  - name: versions
    expr: COUNT(*)
$$;

DESCRIBE TABLE EXTENDED demo_genie_scd2.west.orders_mv;

SELECT o.order_id, h.tier, MEASURE(o.sales) AS sales
FROM demo_genie_scd2.east.orders_mv AS o LEFT JOIN demo_genie_scd2.east.history_mv AS h
ON o.customer_id = h.customer_id
    AND o.order_ts >= h.valid_from
    AND (o.order_ts < h.valid_to OR h.valid_to IS NULL)
GROUP BY ALL ORDER BY 1;

SELECT h.tier, MEASURE(o.sales) AS sales
FROM demo_genie_scd2.east.orders_mv AS o LEFT JOIN demo_genie_scd2.east.history_mv AS h
ON o.customer_id = h.customer_id
    AND o.order_ts >= h.valid_from
    AND (o.order_ts < h.valid_to OR h.valid_to IS NULL)
GROUP BY ALL ORDER BY 1;

CREATE VIEW demo_genie_scd2.data.joined_mv
WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_genie_scd2.data.orders
joins:
  - name: h
    source: demo_genie_scd2.data.history
    cardinality: many_to_one
    on: >
      source.customer_id = h.customer_id
      AND source.order_ts >= h.valid_from
      AND (source.order_ts < h.valid_to OR h.valid_to IS NULL)
dimensions:
  - name: order_id
    expr: source.order_id
  - name: tier
    expr: h.tier
measures:
  - name: sales
    expr: SUM(source.amount)
$$;

SELECT order_id, tier, MEASURE(sales) AS sales FROM demo_genie_scd2.data.joined_mv GROUP BY ALL ORDER BY 1;

SELECT tier, MEASURE(sales) AS sales FROM demo_genie_scd2.data.joined_mv GROUP BY ALL ORDER BY 1;

