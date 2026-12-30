-- 01-model.sql と 02-checks.sql の後、作成した検証専用カタログで1回だけ実行。テスト行を追加する。

-- A 対照。請求書を参照する3本を解除し、元に戻す。各段階で同じ残高SQLを実行
-- A1
SELECT count(*) FROM demo_metric_otc.information_schema.table_constraints WHERE constraint_type='RELATIONSHIP';

-- A2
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

-- A3
ALTER VIEW demo_metric_otc.default.invoice_lines_mv DROP CONSTRAINT invoice_lines_to_invoices;

-- A4
ALTER VIEW demo_metric_otc.default.refunds_mv DROP CONSTRAINT refunds_to_invoices;

-- A5
ALTER VIEW demo_metric_otc.default.allocations_mv DROP CONSTRAINT allocations_to_invoices;

-- A6
SELECT count(*) FROM demo_metric_otc.information_schema.table_constraints WHERE constraint_type='RELATIONSHIP';

-- A7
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

-- A8
ALTER VIEW demo_metric_otc.default.invoice_lines_mv ADD CONSTRAINT invoice_lines_to_invoices
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.invoices_mv USING (invoice_id);

-- A9
ALTER VIEW demo_metric_otc.default.refunds_mv ADD CONSTRAINT refunds_to_invoices
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.invoices_mv USING (invoice_id);

-- A10
ALTER VIEW demo_metric_otc.default.allocations_mv ADD CONSTRAINT allocations_to_invoices
    MANY TO ONE RELATIONSHIP TO demo_metric_otc.default.invoices_mv USING (invoice_id);

-- A11
SELECT count(*) FROM demo_metric_otc.information_schema.table_constraints WHERE constraint_type='RELATIONSHIP';

-- A12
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


-- B 元の返品に不一致がないか確認
-- B1
SELECT r.refund_id, count(b.bill_line_id) AS matches
FROM demo_metric_otc.default.refunds r LEFT JOIN demo_metric_otc.default.invoice_lines b USING (bill_line_id)
GROUP BY r.refund_id HAVING count(b.bill_line_id) <> 1 ORDER BY 1;


-- C 請求書3は出荷明細3の未請求1個を請求、消込なし。4は明細なし
-- C1
INSERT INTO demo_metric_otc.default.invoices VALUES (3,11,DATE '2026-02-03'),(4,11,DATE '2026-02-03');

-- C2
INSERT INTO demo_metric_otc.default.invoice_lines VALUES (5,3,3,1,50);

-- C3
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


-- D 事前集計の有無と結合方法を比較。貸方控除前
-- D1
SELECT i.invoice_id, count(*) AS rows_joined, sum(b.billed) AS gross, sum(a.applied) AS applied
FROM demo_metric_otc.default.invoices i
INNER JOIN demo_metric_otc.default.invoice_lines b USING (invoice_id)
INNER JOIN demo_metric_otc.default.allocations a USING (invoice_id)
GROUP BY i.invoice_id ORDER BY 1;

-- D2
SELECT i.invoice_id, count(*) AS rows_joined, sum(b.billed) AS gross, sum(a.applied) AS applied
FROM demo_metric_otc.default.invoices i
LEFT JOIN demo_metric_otc.default.invoice_lines b USING (invoice_id)
LEFT JOIN demo_metric_otc.default.allocations a USING (invoice_id)
GROUP BY i.invoice_id ORDER BY 1;

-- D3
SELECT i.invoice_id, count(*) AS rows_joined, sum(b.billed) AS gross, sum(a.applied) AS applied
FROM demo_metric_otc.default.invoices i
INNER JOIN (SELECT invoice_id,sum(billed) AS billed FROM demo_metric_otc.default.invoice_lines GROUP BY invoice_id) b USING (invoice_id)
INNER JOIN (SELECT invoice_id,sum(applied) AS applied FROM demo_metric_otc.default.allocations GROUP BY invoice_id) a USING (invoice_id)
GROUP BY i.invoice_id ORDER BY 1;

-- D4
SELECT i.invoice_id, count(*) AS rows_joined, sum(b.billed) AS gross, sum(a.applied) AS applied
FROM demo_metric_otc.default.invoices i
LEFT JOIN (SELECT invoice_id,sum(billed) AS billed FROM demo_metric_otc.default.invoice_lines GROUP BY invoice_id) b USING (invoice_id)
LEFT JOIN (SELECT invoice_id,sum(applied) AS applied FROM demo_metric_otc.default.allocations GROUP BY invoice_id) a USING (invoice_id)
GROUP BY i.invoice_id ORDER BY 1;


-- E 存在しない明細を参照する返品7を追加
-- E1
INSERT INTO demo_metric_otc.default.refunds VALUES (3,999,7);

-- E2
SELECT r.refund_id, count(b.bill_line_id) AS matches
FROM demo_metric_otc.default.refunds r LEFT JOIN demo_metric_otc.default.invoice_lines b USING (bill_line_id)
GROUP BY r.refund_id HAVING count(b.bill_line_id) <> 1 ORDER BY 1;

-- E3
SELECT invoice_id, MEASURE(total_refund) AS credit FROM demo_metric_otc.default.refunds_mv GROUP BY invoice_id ORDER BY 1 NULLS LAST;

-- E4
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


-- F 重複キーの影響を独立したCTEで再現。テーブルは変更しない
-- F1
WITH duplicated AS (
    SELECT * FROM demo_metric_otc.default.invoice_lines
    UNION ALL SELECT * FROM demo_metric_otc.default.invoice_lines WHERE bill_line_id=3
)
SELECT r.refund_id, count(b.bill_line_id) AS matches, sum(r.refund) AS joined_credit
FROM demo_metric_otc.default.refunds r LEFT JOIN duplicated b USING (bill_line_id)
GROUP BY r.refund_id ORDER BY 1;

-- 内容確認後、自分で作成した検証専用カタログのみ削除する。
-- DROP CATALOG demo_metric_otc CASCADE;
