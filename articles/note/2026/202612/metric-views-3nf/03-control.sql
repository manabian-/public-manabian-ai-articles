-- 01 新規専用カタログでのみ実行。既存なら中止し、全てのカタログ名を変更する。
CREATE CATALOG demo_metric_control;

-- 02 正規化した合成データ
CREATE TABLE demo_metric_control.default.regions USING DELTA AS SELECT * FROM VALUES (1,'East'),(2,'West') AS v(region_id,region_name);

CREATE TABLE demo_metric_control.default.customers USING DELTA AS SELECT * FROM VALUES (11,1),(12,2) AS v(customer_id,region_id);

CREATE TABLE demo_metric_control.default.orders USING DELTA AS SELECT * FROM VALUES (1,11),(2,12) AS v(order_id,customer_id);

CREATE TABLE demo_metric_control.default.categories USING DELTA AS SELECT * FROM VALUES (1,'A'),(2,'B') AS v(category_id,category_name);

CREATE TABLE demo_metric_control.default.products USING DELTA AS SELECT * FROM VALUES (7,1),(8,2) AS v(product_id,category_id);

CREATE TABLE demo_metric_control.default.lines USING DELTA AS SELECT * FROM VALUES (1,1,7,100),(2,1,8,200),(3,2,7,100) AS v(line_id,order_id,product_id,amount);

CREATE TABLE demo_metric_control.default.refunds USING DELTA AS SELECT * FROM VALUES (1,1,20),(2,1,30) AS v(refund_id,line_id,refund);

CREATE TABLE demo_metric_control.default.payments USING DELTA AS SELECT * FROM VALUES (1,1,100),(2,1,200),(3,2,100) AS v(payment_id,order_id,paid);

CREATE TABLE demo_metric_control.default.tags USING DELTA AS SELECT * FROM VALUES (1,'red'),(2,'sale') AS v(tag_id,tag_name);

CREATE TABLE demo_metric_control.default.product_tags USING DELTA AS SELECT * FROM VALUES (7,1),(7,2),(8,2) AS v(product_id,tag_id);

-- 03 各表の Metric View と、注文・商品キーを補った返品ビュー
CREATE VIEW demo_metric_control.default.regions_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.regions
dimensions:
  - name: region_id
    expr: source.region_id
  - name: region_name
    expr: source.region_name
$$;

CREATE VIEW demo_metric_control.default.customers_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.customers
dimensions:
  - name: customer_id
    expr: source.customer_id
  - name: region_id
    expr: source.region_id
$$;

CREATE VIEW demo_metric_control.default.orders_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.orders
dimensions:
  - name: order_id
    expr: source.order_id
  - name: customer_id
    expr: source.customer_id
$$;

CREATE VIEW demo_metric_control.default.categories_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.categories
dimensions:
  - name: category_id
    expr: source.category_id
  - name: category_name
    expr: source.category_name
$$;

CREATE VIEW demo_metric_control.default.products_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.products
dimensions:
  - name: product_id
    expr: source.product_id
  - name: category_id
    expr: source.category_id
$$;

CREATE VIEW demo_metric_control.default.lines_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.lines
dimensions:
  - name: line_id
    expr: source.line_id
  - name: order_id
    expr: source.order_id
  - name: product_id
    expr: source.product_id
measures:
  - name: total_amount
    expr: SUM(source.amount)
$$;

CREATE VIEW demo_metric_control.default.refunds_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.refunds
dimensions:
  - name: refund_id
    expr: source.refund_id
  - name: line_id
    expr: source.line_id
measures:
  - name: total_refund
    expr: SUM(source.refund)
$$;

CREATE VIEW demo_metric_control.default.payments_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.payments
dimensions:
  - name: payment_id
    expr: source.payment_id
  - name: order_id
    expr: source.order_id
measures:
  - name: total_paid
    expr: SUM(source.paid)
$$;

CREATE VIEW demo_metric_control.default.tags_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.tags
dimensions:
  - name: tag_id
    expr: source.tag_id
  - name: tag_name
    expr: source.tag_name
$$;

CREATE VIEW demo_metric_control.default.product_tags_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.product_tags
dimensions:
  - name: product_id
    expr: source.product_id
  - name: tag_id
    expr: source.tag_id
$$;

CREATE VIEW demo_metric_control.default.refunds_by_key_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: |
  SELECT r.*, l.order_id, l.product_id
  FROM demo_metric_control.default.refunds r LEFT JOIN demo_metric_control.default.lines l USING (line_id)
dimensions:
  - name: order_id
    expr: source.order_id
  - name: product_id
    expr: source.product_id
  - name: refund_id
    expr: source.refund_id
  - name: line_id
    expr: source.line_id
measures:
  - name: total_refund
    expr: SUM(source.refund)
$$;

-- 04 関係の追加前。売上400。04-negative.sql のテスト1をここでも実行できる。
SELECT MEASURE(total_amount) AS sales FROM demo_metric_control.default.lines_mv;

-- 05 関係を登録。明細・返品・入金の間に直接の辺は置かない。
ALTER VIEW demo_metric_control.default.customers_mv ADD CONSTRAINT customers_to_regions
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.regions_mv USING (region_id);

ALTER VIEW demo_metric_control.default.orders_mv ADD CONSTRAINT orders_to_customers
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.customers_mv USING (customer_id);

ALTER VIEW demo_metric_control.default.products_mv ADD CONSTRAINT products_to_categories
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.categories_mv USING (category_id);

ALTER VIEW demo_metric_control.default.lines_mv ADD CONSTRAINT lines_to_orders
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.orders_mv USING (order_id);

ALTER VIEW demo_metric_control.default.lines_mv ADD CONSTRAINT lines_to_products
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.products_mv USING (product_id);

ALTER VIEW demo_metric_control.default.payments_mv ADD CONSTRAINT payments_to_orders
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.orders_mv USING (order_id);

ALTER VIEW demo_metric_control.default.product_tags_mv ADD CONSTRAINT product_tags_to_products
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.products_mv USING (product_id);

ALTER VIEW demo_metric_control.default.product_tags_mv ADD CONSTRAINT product_tags_to_tags
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.tags_mv USING (tag_id);

ALTER VIEW demo_metric_control.default.refunds_by_key_mv ADD CONSTRAINT refunds_by_key_to_orders
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.orders_mv USING (order_id);

ALTER VIEW demo_metric_control.default.refunds_by_key_mv ADD CONSTRAINT refunds_by_key_to_products
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.products_mv USING (product_id);

-- 06 10本と売上400を確認。04-negative.sql のテスト1と2を別途実行できる。
SELECT table_name, constraint_name FROM demo_metric_control.information_schema.table_constraints WHERE constraint_type='RELATIONSHIP' ORDER BY 1,2;

SELECT MEASURE(total_amount) AS sales FROM demo_metric_control.default.lines_mv;

-- 07 固定経路を持つ別の売上ビュー
CREATE VIEW demo_metric_control.default.sales_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_control.default.lines
joins:
  - name: ord
    source: demo_metric_control.default.orders
    on: source.order_id = ord.order_id
    joins:
      - name: cust
        source: demo_metric_control.default.customers
        on: ord.customer_id = cust.customer_id
        joins:
          - name: reg
            source: demo_metric_control.default.regions
            on: cust.region_id = reg.region_id
  - name: prod
    source: demo_metric_control.default.products
    on: source.product_id = prod.product_id
    joins:
      - name: cat
        source: demo_metric_control.default.categories
        on: prod.category_id = cat.category_id
dimensions:
  - name: region_name
    expr: ord.cust.reg.region_name
  - name: category_name
    expr: prod.cat.category_name
measures:
  - name: sales
    expr: SUM(source.amount)
$$;

-- 08 East A 100、East B 200、West A 100
SELECT region_name, category_name, MEASURE(sales) AS sales
FROM demo_metric_control.default.sales_mv GROUP BY ALL ORDER BY 1,2;

-- 09 誤集計の再現。7行、900、100、1000、300
SELECT count(*) AS rows_joined, sum(amount) AS sales, sum(refund) AS refunds,
    sum(paid) AS payments, sum(DISTINCT amount) AS distinct_sales
FROM demo_metric_control.default.lines LEFT JOIN demo_metric_control.default.refunds USING (line_id)
LEFT JOIN demo_metric_control.default.payments USING (order_id);

-- 10 注文別に集約して突合。1は300/50/300、2は100/0/100
WITH s AS (
    SELECT order_id, MEASURE(total_amount) AS sales FROM demo_metric_control.default.lines_mv GROUP BY order_id
), r AS (
    SELECT order_id, MEASURE(total_refund) AS refunds FROM demo_metric_control.default.refunds_by_key_mv GROUP BY order_id
), p AS (
    SELECT order_id, MEASURE(total_paid) AS payments FROM demo_metric_control.default.payments_mv GROUP BY order_id
)
SELECT o.order_id, s.sales, coalesce(r.refunds,0) AS refunds, p.payments
FROM demo_metric_control.default.orders o LEFT JOIN s USING (order_id)
LEFT JOIN r USING (order_id) LEFT JOIN p USING (order_id) ORDER BY 1;

-- 11 商品別に集約してカテゴリで突合。Aは200/50、Bは200/0
WITH s AS (
    SELECT product_id, MEASURE(total_amount) AS sales FROM demo_metric_control.default.lines_mv GROUP BY product_id
), r AS (
    SELECT product_id, MEASURE(total_refund) AS refunds FROM demo_metric_control.default.refunds_by_key_mv GROUP BY product_id
)
SELECT c.category_name, sum(s.sales) AS sales, sum(coalesce(r.refunds,0)) AS refunds
FROM demo_metric_control.default.products p JOIN demo_metric_control.default.categories c USING (category_id)
LEFT JOIN s USING (product_id) LEFT JOIN r USING (product_id) GROUP BY 1 ORDER BY 1;

-- 12 タグによる重複。600
SELECT sum(amount) AS sales FROM demo_metric_control.default.lines JOIN demo_metric_control.default.product_tags USING (product_id);

-- 13 対象商品の抽出。400
SELECT sum(amount) AS sales FROM demo_metric_control.default.lines l WHERE EXISTS (
    SELECT 1 FROM demo_metric_control.default.product_tags t WHERE t.product_id=l.product_id AND t.tag_id IN (1,2)
);

-- 14 全タグに均等配賦。400
SELECT sum(amount / n) AS allocated FROM demo_metric_control.default.lines JOIN (
    SELECT *, count(*) OVER (PARTITION BY product_id) AS n FROM demo_metric_control.default.product_tags
) USING (product_id);

-- 15 Metric View 同士を明示的に結合。A 200、B 200
WITH s AS (
    SELECT product_id, MEASURE(total_amount) AS sales FROM demo_metric_control.default.lines_mv GROUP BY product_id
), p AS (
    SELECT product_id, category_id FROM demo_metric_control.default.products_mv
), c AS (
    SELECT category_id, category_name FROM demo_metric_control.default.categories_mv
)
SELECT c.category_name, sum(s.sales) AS sales
FROM s JOIN p USING (product_id) JOIN c USING (category_id)
GROUP BY 1 ORDER BY 1;

-- 16 反例。商品7にタグが2件あるのに MANY TO ONE が登録できる。確認後に解除する。
ALTER VIEW demo_metric_control.default.products_mv ADD CONSTRAINT test_false_one
    MANY TO ONE RELATIONSHIP TO demo_metric_control.default.product_tags_mv USING (product_id);

SELECT product_id, count(*) AS matches FROM demo_metric_control.default.product_tags
GROUP BY 1 HAVING count(*) > 1;

DESCRIBE TABLE EXTENDED demo_metric_control.default.products_mv;

ALTER VIEW demo_metric_control.default.products_mv DROP CONSTRAINT test_false_one;

-- 17 返品の孤児0、明細キー重複なし、元表合計400、50、400
SELECT count(*) AS unmatched_refunds FROM demo_metric_control.default.refunds r
LEFT ANTI JOIN demo_metric_control.default.lines l USING (line_id);

SELECT line_id, count(*) AS n FROM demo_metric_control.default.lines GROUP BY 1 HAVING count(*) > 1;

SELECT sum(amount) AS sales FROM demo_metric_control.default.lines;

SELECT sum(refund) AS refunds FROM demo_metric_control.default.refunds;

SELECT sum(paid) AS payments FROM demo_metric_control.default.payments;


-- 18 対照実験。明細からの関係2本を外す。残り8本。明示結合と固定経路は同じ結果。
ALTER VIEW demo_metric_control.default.lines_mv DROP CONSTRAINT lines_to_orders;

ALTER VIEW demo_metric_control.default.lines_mv DROP CONSTRAINT lines_to_products;

SELECT table_name, constraint_name FROM demo_metric_control.information_schema.table_constraints WHERE constraint_type='RELATIONSHIP' ORDER BY 1,2;

WITH s AS (
    SELECT product_id, MEASURE(total_amount) AS sales FROM demo_metric_control.default.lines_mv GROUP BY product_id
), p AS (
    SELECT product_id, category_id FROM demo_metric_control.default.products_mv
), c AS (
    SELECT category_id, category_name FROM demo_metric_control.default.categories_mv
)
SELECT c.category_name, sum(s.sales) AS sales
FROM s JOIN p USING (product_id) JOIN c USING (category_id)
GROUP BY 1 ORDER BY 1;

SELECT region_name, category_name, MEASURE(sales) AS sales
FROM demo_metric_control.default.sales_mv GROUP BY ALL ORDER BY 1,2;


-- 検証専用カタログの内容を確認し、後片付け時のみ次の行を実行する。
-- DROP CATALOG demo_metric_control CASCADE;
