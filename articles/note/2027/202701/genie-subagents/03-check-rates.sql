-- 2026年11月。売上は月地域ごと1行、返金は複数行。元データは変更しない。
WITH s AS (
    SELECT * FROM sales WHERE month = '2026-11'
), r AS (
    SELECT * FROM returns WHERE month = '2026-11'
)
SELECT coalesce(s.region, 'Total') AS area,
       sum(s.sales_yen) AS raw_join_sales,
       sum(r.refund_yen) AS refunds,
       round(100 * sum(r.refund_yen) / sum(s.sales_yen), 4) AS raw_join_pct,
       round(100 * avg(r.refund_yen / s.sales_yen), 4) AS avg_row_pct
FROM s JOIN r USING (month, region)
GROUP BY GROUPING SETS ((s.region), ())
ORDER BY area
