-- 新規専用カタログで実行。既存なら中止。
CREATE CATALOG demo_metric_otc;

CREATE TABLE demo_metric_otc.default.regions USING DELTA AS
SELECT * FROM VALUES (1,'East'),(2,'West') AS v(region_id,region_name);

CREATE TABLE demo_metric_otc.default.customers USING DELTA AS
SELECT * FROM VALUES (11,1),(12,2) AS v(customer_id,region_id);

CREATE TABLE demo_metric_otc.default.orders USING DELTA AS
SELECT * FROM VALUES (1,11),(2,12),(3,11) AS v(order_id,customer_id);

CREATE TABLE demo_metric_otc.default.categories USING DELTA AS
SELECT * FROM VALUES (1,'A'),(2,'B') AS v(category_id,category_name);

CREATE TABLE demo_metric_otc.default.products USING DELTA AS
SELECT * FROM VALUES (7,1),(8,2) AS v(product_id,category_id);

CREATE TABLE demo_metric_otc.default.lines USING DELTA AS
SELECT * FROM VALUES (1,1,7,2,100),(2,1,8,4,200),(3,2,7,2,100),(4,3,7,2,100) AS v(line_id,order_id,product_id,ordered_qty,amount);

CREATE TABLE demo_metric_otc.default.refunds USING DELTA AS
SELECT * FROM VALUES (1,3,20),(2,3,30) AS v(refund_id,bill_line_id,refund);

CREATE TABLE demo_metric_otc.default.payments USING DELTA AS
SELECT * FROM VALUES (1,11,100),(2,11,200),(3,12,100) AS v(payment_id,customer_id,paid);

CREATE TABLE demo_metric_otc.default.tags USING DELTA AS
SELECT * FROM VALUES (1,'red'),(2,'sale') AS v(tag_id,tag_name);

CREATE TABLE demo_metric_otc.default.product_tags USING DELTA AS
SELECT * FROM VALUES (7,1),(7,2),(8,2) AS v(product_id,tag_id);

CREATE TABLE demo_metric_otc.default.shipments USING DELTA AS
SELECT * FROM VALUES (1,DATE '2026-01-29'),(2,DATE '2026-02-01'),(3,DATE '2026-01-30') AS v(shipment_id,shipped_on);

CREATE TABLE demo_metric_otc.default.shipment_lines USING DELTA AS
SELECT * FROM VALUES (1,1,1,1),(2,2,1,1),(3,2,2,2),(4,3,4,2) AS v(ship_line_id,shipment_id,line_id,shipped_qty);

CREATE TABLE demo_metric_otc.default.invoices USING DELTA AS
SELECT * FROM VALUES (1,11,DATE '2026-01-31'),(2,11,DATE '2026-02-02') AS v(invoice_id,customer_id,billed_on);

CREATE TABLE demo_metric_otc.default.invoice_lines USING DELTA AS
SELECT * FROM VALUES (1,1,1,1,50),(2,1,4,2,100),(3,2,2,1,50),(4,2,3,1,50) AS v(bill_line_id,invoice_id,ship_line_id,billed_qty,billed);

CREATE TABLE demo_metric_otc.default.allocations USING DELTA AS
SELECT * FROM VALUES (1,1,80),(1,2,20),(2,1,50),(2,2,30) AS v(payment_id,invoice_id,applied);

CREATE VIEW demo_metric_otc.default.regions_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.regions
dimensions:
  - name: region_id
    expr: source.region_id
  - name: region_name
    expr: source.region_name
$$;

CREATE VIEW demo_metric_otc.default.customers_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.customers
dimensions:
  - name: customer_id
    expr: source.customer_id
  - name: region_id
    expr: source.region_id
$$;

CREATE VIEW demo_metric_otc.default.orders_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.orders
dimensions:
  - name: order_id
    expr: source.order_id
  - name: customer_id
    expr: source.customer_id
$$;

CREATE VIEW demo_metric_otc.default.categories_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.categories
dimensions:
  - name: category_id
    expr: source.category_id
  - name: category_name
    expr: source.category_name
$$;

CREATE VIEW demo_metric_otc.default.products_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.products
dimensions:
  - name: product_id
    expr: source.product_id
  - name: category_id
    expr: source.category_id
$$;

CREATE VIEW demo_metric_otc.default.lines_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.lines
dimensions:
  - name: line_id
    expr: source.line_id
  - name: order_id
    expr: source.order_id
  - name: product_id
    expr: source.product_id
measures:
  - name: total_ordered_qty
    expr: SUM(source.ordered_qty)
  - name: total_amount
    expr: SUM(source.amount)
$$;

CREATE VIEW demo_metric_otc.default.refunds_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: |
  SELECT r.*, b.invoice_id FROM demo_metric_otc.default.refunds r
  LEFT JOIN demo_metric_otc.default.invoice_lines b USING (bill_line_id)
dimensions:
  - name: refund_id
    expr: source.refund_id
  - name: bill_line_id
    expr: source.bill_line_id
  - name: invoice_id
    expr: source.invoice_id
measures:
  - name: total_refund
    expr: SUM(source.refund)
$$;

CREATE VIEW demo_metric_otc.default.payments_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.payments
dimensions:
  - name: payment_id
    expr: source.payment_id
  - name: customer_id
    expr: source.customer_id
measures:
  - name: total_paid
    expr: SUM(source.paid)
$$;

CREATE VIEW demo_metric_otc.default.tags_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.tags
dimensions:
  - name: tag_id
    expr: source.tag_id
  - name: tag_name
    expr: source.tag_name
$$;

CREATE VIEW demo_metric_otc.default.product_tags_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.product_tags
dimensions:
  - name: product_id
    expr: source.product_id
  - name: tag_id
    expr: source.tag_id
$$;

CREATE VIEW demo_metric_otc.default.shipments_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.shipments
dimensions:
  - name: shipment_id
    expr: source.shipment_id
  - name: shipped_on
    expr: source.shipped_on
$$;

CREATE VIEW demo_metric_otc.default.shipment_lines_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.shipment_lines
dimensions:
  - name: ship_line_id
    expr: source.ship_line_id
  - name: shipment_id
    expr: source.shipment_id
  - name: line_id
    expr: source.line_id
measures:
  - name: total_shipped_qty
    expr: SUM(source.shipped_qty)
$$;

CREATE VIEW demo_metric_otc.default.invoices_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.invoices
dimensions:
  - name: invoice_id
    expr: source.invoice_id
  - name: customer_id
    expr: source.customer_id
  - name: billed_on
    expr: source.billed_on
$$;

CREATE VIEW demo_metric_otc.default.invoice_lines_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: |
  SELECT b.*, s.line_id FROM demo_metric_otc.default.invoice_lines b
  LEFT JOIN demo_metric_otc.default.shipment_lines s USING (ship_line_id)
dimensions:
  - name: bill_line_id
    expr: source.bill_line_id
  - name: invoice_id
    expr: source.invoice_id
  - name: ship_line_id
    expr: source.ship_line_id
  - name: line_id
    expr: source.line_id
measures:
  - name: total_billed_qty
    expr: SUM(source.billed_qty)
  - name: total_billed
    expr: SUM(source.billed)
$$;

CREATE VIEW demo_metric_otc.default.allocations_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.allocations
dimensions:
  - name: payment_id
    expr: source.payment_id
  - name: invoice_id
    expr: source.invoice_id
measures:
  - name: total_applied
    expr: SUM(source.applied)
$$;

CREATE VIEW demo_metric_otc.default.line_keys_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.lines
dimensions:
  - name: line_id
    expr: source.line_id
  - name: order_id
    expr: source.order_id
  - name: product_id
    expr: source.product_id
$$;

CREATE VIEW demo_metric_otc.default.payment_keys_mv WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: demo_metric_otc.default.payments
dimensions:
  - name: payment_id
    expr: source.payment_id
  - name: customer_id
    expr: source.customer_id
$$;

ALTER VIEW demo_metric_otc.default.customers_mv ADD CONSTRAINT customers_to_regions
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.regions_mv USING (region_id);

ALTER VIEW demo_metric_otc.default.orders_mv ADD CONSTRAINT orders_to_customers
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.customers_mv USING (customer_id);

ALTER VIEW demo_metric_otc.default.products_mv ADD CONSTRAINT products_to_categories
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.categories_mv USING (category_id);

ALTER VIEW demo_metric_otc.default.product_tags_mv ADD CONSTRAINT product_tags_to_products
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.products_mv USING (product_id);

ALTER VIEW demo_metric_otc.default.product_tags_mv ADD CONSTRAINT product_tags_to_tags
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.tags_mv USING (tag_id);

ALTER VIEW demo_metric_otc.default.line_keys_mv ADD CONSTRAINT line_keys_to_orders
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.orders_mv USING (order_id);

ALTER VIEW demo_metric_otc.default.line_keys_mv ADD CONSTRAINT line_keys_to_products
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.products_mv USING (product_id);

ALTER VIEW demo_metric_otc.default.lines_mv ADD CONSTRAINT lines_to_line_keys
    ONE TO ONE RELATIONSHIP TO demo_metric_otc.default.line_keys_mv USING (line_id);

ALTER VIEW demo_metric_otc.default.shipment_lines_mv ADD CONSTRAINT shipment_lines_to_line_keys
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.line_keys_mv USING (line_id);

ALTER VIEW demo_metric_otc.default.shipment_lines_mv ADD CONSTRAINT shipment_lines_to_shipments
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.shipments_mv USING (shipment_id);

ALTER VIEW demo_metric_otc.default.invoice_lines_mv ADD CONSTRAINT invoice_lines_to_line_keys
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.line_keys_mv USING (line_id);

ALTER VIEW demo_metric_otc.default.invoice_lines_mv ADD CONSTRAINT invoice_lines_to_invoices
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.invoices_mv USING (invoice_id);

ALTER VIEW demo_metric_otc.default.invoices_mv ADD CONSTRAINT invoices_to_customers
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.customers_mv USING (customer_id);

ALTER VIEW demo_metric_otc.default.refunds_mv ADD CONSTRAINT refunds_to_invoices
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.invoices_mv USING (invoice_id);

ALTER VIEW demo_metric_otc.default.payments_mv ADD CONSTRAINT payments_to_payment_keys
    ONE TO ONE RELATIONSHIP TO demo_metric_otc.default.payment_keys_mv USING (payment_id);

ALTER VIEW demo_metric_otc.default.payment_keys_mv ADD CONSTRAINT payment_keys_to_customers
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.customers_mv USING (customer_id);

ALTER VIEW demo_metric_otc.default.allocations_mv ADD CONSTRAINT allocations_to_payment_keys
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.payment_keys_mv USING (payment_id);

ALTER VIEW demo_metric_otc.default.allocations_mv ADD CONSTRAINT allocations_to_invoices
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.invoices_mv USING (invoice_id);
