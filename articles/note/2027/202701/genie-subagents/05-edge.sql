WITH s(region, amount) AS (VALUES ('A',100),('A',200),('B',400)), r(region,refund) AS (VALUES ('A',10),('A',20)),
orig AS (SELECT s.region, sum(amount) a, sum(refund) b FROM s JOIN (SELECT region,sum(refund) refund FROM r GROUP BY region) r USING(region) GROUP BY s.region),
fixed AS (SELECT s.region, amount a,coalesce(refund,0) b FROM (SELECT region,sum(amount) amount FROM s GROUP BY region) s LEFT JOIN (SELECT region,sum(refund) refund FROM r GROUP BY region) r USING(region))
SELECT 'orig',* FROM orig UNION ALL SELECT 'fixed',* FROM fixed ORDER BY 1,2