-- 1. 登録数と方向
SELECT table_name, constraint_name FROM demo_metric_otc.information_schema.table_constraints
WHERE constraint_type='RELATIONSHIP' ORDER BY 1,2;

-- 2. 受注明細単位で出荷と請求を突合。未出荷も残す
WITH l AS (
    SELECT line_id, MEASURE(total_ordered_qty) AS qty, MEASURE(total_amount) AS booked
    FROM demo_metric_otc.default.lines_mv GROUP BY line_id
), s AS (
    SELECT line_id, MEASURE(total_shipped_qty) AS shipped
    FROM demo_metric_otc.default.shipment_lines_mv GROUP BY line_id
), b AS (
    SELECT line_id, MEASURE(total_billed_qty) AS billed_qty, MEASURE(total_billed) AS billed
    FROM demo_metric_otc.default.invoice_lines_mv GROUP BY line_id
)
SELECT k.order_id, l.line_id, l.booked, l.qty, coalesce(s.shipped,0) AS shipped,
    l.qty-coalesce(s.shipped,0) AS open_qty, coalesce(b.billed_qty,0) AS billed_qty,
    coalesce(s.shipped,0)-coalesce(b.billed_qty,0) AS unbilled_qty, coalesce(b.billed,0) AS billed
FROM l JOIN demo_metric_otc.default.lines k USING (line_id)
LEFT JOIN s USING (line_id) LEFT JOIN b USING (line_id) ORDER BY 1,2;

-- 3. 請求書単位の売掛残。返品は貸方として一度だけ減額
WITH b AS (
    SELECT invoice_id, MEASURE(total_billed) AS gross FROM demo_metric_otc.default.invoice_lines_mv GROUP BY invoice_id
), r AS (
    SELECT invoice_id, MEASURE(total_refund) AS credit FROM demo_metric_otc.default.refunds_mv GROUP BY invoice_id
), a AS (
    SELECT invoice_id, MEASURE(total_applied) AS applied FROM demo_metric_otc.default.allocations_mv GROUP BY invoice_id
)
SELECT i.invoice_id, b.gross, coalesce(r.credit,0) AS credit, coalesce(a.applied,0) AS applied,
    b.gross-coalesce(r.credit,0)-coalesce(a.applied,0) AS outstanding
FROM demo_metric_otc.default.invoices i LEFT JOIN b USING (invoice_id)
LEFT JOIN r USING (invoice_id) LEFT JOIN a USING (invoice_id) ORDER BY 1;

-- 4. 入金単位で未消込を求める
WITH p AS (
    SELECT payment_id, MEASURE(total_paid) AS paid FROM demo_metric_otc.default.payments_mv GROUP BY payment_id
), a AS (
    SELECT payment_id, MEASURE(total_applied) AS applied FROM demo_metric_otc.default.allocations_mv GROUP BY payment_id
)
SELECT k.customer_id,p.payment_id,p.paid,coalesce(a.applied,0) AS applied,
    p.paid-coalesce(a.applied,0) AS unapplied
FROM p JOIN demo_metric_otc.default.payments k USING (payment_id) LEFT JOIN a USING (payment_id) ORDER BY 1,2;

-- 5. 誤集計の再現。請求明細と消込を直接結ぶ
SELECT sum(billed) AS wrong_billed, sum(applied) AS wrong_applied
FROM demo_metric_otc.default.invoice_lines JOIN demo_metric_otc.default.allocations USING (invoice_id);

-- 6. 合算請求と分割請求を識別する
SELECT b.invoice_id, l.order_id, sum(b.billed) AS gross
FROM demo_metric_otc.default.invoice_lines b JOIN demo_metric_otc.default.shipment_lines s USING (ship_line_id)
JOIN demo_metric_otc.default.lines l USING (line_id) GROUP BY 1,2 ORDER BY 1,2;

-- 7. 出荷日と請求日の別集計。差は月間の増減
WITH s AS (
    SELECT date_trunc('MONTH',shipped_on) AS m, sum(shipped_qty) AS shipped
    FROM demo_metric_otc.default.shipments JOIN demo_metric_otc.default.shipment_lines USING (shipment_id) GROUP BY 1
), b AS (
    SELECT date_trunc('MONTH',billed_on) AS m, sum(billed_qty) AS billed
    FROM demo_metric_otc.default.invoices JOIN demo_metric_otc.default.invoice_lines USING (invoice_id) GROUP BY 1
)
SELECT m, shipped, billed, coalesce(shipped,0)-coalesce(billed,0) AS delta_qty
FROM s FULL JOIN b USING (m) ORDER BY 1;

-- 8. 請求先と注文顧客の不一致、消込先違い、過剰出荷、過剰請求の件数
SELECT 'billing_customer' AS issue, count(*) AS n
FROM demo_metric_otc.default.invoice_lines b LEFT JOIN demo_metric_otc.default.invoices i USING (invoice_id)
LEFT JOIN demo_metric_otc.default.shipment_lines s USING (ship_line_id) LEFT JOIN demo_metric_otc.default.lines l USING (line_id)
LEFT JOIN demo_metric_otc.default.orders o USING (order_id)
WHERE i.customer_id IS NULL OR o.customer_id IS NULL OR i.customer_id<>o.customer_id
UNION ALL
SELECT 'payment_customer',count(*) FROM demo_metric_otc.default.allocations a
LEFT JOIN demo_metric_otc.default.payments p USING (payment_id) LEFT JOIN demo_metric_otc.default.invoices i USING (invoice_id)
WHERE i.customer_id IS NULL OR p.customer_id IS NULL OR i.customer_id<>p.customer_id
UNION ALL
SELECT 'overship',count(*) FROM (
    SELECT line_id FROM demo_metric_otc.default.shipment_lines JOIN demo_metric_otc.default.lines USING (line_id)
    GROUP BY line_id HAVING sum(shipped_qty)>max(ordered_qty)
)
UNION ALL
SELECT 'overbill',count(*) FROM (
    SELECT ship_line_id FROM demo_metric_otc.default.invoice_lines JOIN demo_metric_otc.default.shipment_lines USING (ship_line_id)
    GROUP BY ship_line_id HAVING sum(billed_qty)>max(shipped_qty)
) ORDER BY 1;
