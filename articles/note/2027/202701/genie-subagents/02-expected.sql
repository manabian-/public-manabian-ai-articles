-- 読み取り専用。合成データを置いた検証用スキーマで実行。
-- 売上がある月・地域を対象とし、返金行がない場合は0円。金額は非NULLを前提とする。
WITH sales_by_region AS (
  SELECT month, region, sum(sales_yen) AS sales_yen
  FROM sales GROUP BY month, region
), refunds AS (
  SELECT month, region, sum(refund_yen) AS refund_yen
  FROM returns GROUP BY month, region
), monthly AS (
  SELECT s.month, s.region, s.sales_yen, coalesce(r.refund_yen, 0) AS refund_yen
  FROM sales_by_region s LEFT JOIN refunds r
    ON s.month = r.month AND s.region = r.region
)
SELECT month, region AS area,
       sum(sales_yen) AS sales_yen,
       sum(refund_yen) AS refund_yen,
       sum(sales_yen) - sum(refund_yen) AS net_yen,
       round(100.0 * sum(refund_yen) / nullif(sum(sales_yen), 0), 2) AS refund_pct
FROM monthly
GROUP BY month, region
UNION ALL
SELECT month, 'Total' AS area,
       sum(sales_yen) AS sales_yen,
       sum(refund_yen) AS refund_yen,
       sum(sales_yen) - sum(refund_yen) AS net_yen,
       round(100.0 * sum(refund_yen) / nullif(sum(sales_yen), 0), 2) AS refund_pct
FROM monthly
GROUP BY month
ORDER BY month, area;
