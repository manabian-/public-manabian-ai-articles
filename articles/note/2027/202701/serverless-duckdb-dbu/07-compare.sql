-- SQL エディターで各パラメーターに実際の ID を文字列で指定する
WITH runs AS (
  SELECT * FROM VALUES
    ('A', :job_a, :run_a, :task_a),
    ('B', :job_b, :run_b, :task_b),
    ('C', :job_c, :run_c, :task_c),
    ('D', :job_d, :run_d, :task_d)
  AS r(pattern, job_id, run_id, task_id)
),
totals AS (
  SELECT r.pattern,
         count(u.record_id) AS records,
         collect_set(u.sku_name) AS skus,
         sum(u.usage_quantity) AS units
  FROM runs AS r
  LEFT JOIN system.billing.usage AS u
    ON u.workspace_id = :workspace_id
   AND u.usage_unit = 'DBU'
   AND u.usage_metadata.job_id = r.job_id
   AND u.usage_metadata.job_run_id IN (r.run_id, r.task_id)
  GROUP BY r.pattern
),
baseline AS (
  SELECT *, max(CASE WHEN pattern = 'D' THEN units END)
            OVER () AS spark_units
  FROM totals
)
SELECT pattern, records, skus,
       round(100 * try_divide(units, spark_units), 2) AS dbu_index,
       round(100 * (1 - try_divide(units, spark_units)), 2) AS reduction_pct
FROM baseline
ORDER BY pattern;
