WITH expenses AS (
  SELECT * FROM ontop_explorer.demo.expenses
), policies AS (
  SELECT policy, category, threshold, CAST(NULL AS STRING) AS required_role
  FROM ontop_explorer.demo.policies
), previous_result AS (
SELECT e.*, p.threshold, p.required_role,
    CASE
        WHEN p.threshold IS NULL OR amount IS NULL OR amount < 0 THEN 'REVIEW'
        WHEN amount > threshold AND COALESCE(signer,'') <> required_role THEN 'HOLD'
        ELSE 'CLEAR'
    END AS decision,
    CASE
        WHEN p.threshold IS NULL OR amount IS NULL OR amount < 0 THEN 'missing or invalid input'
        WHEN amount <= threshold THEN 'at or below limit'
        WHEN signer = required_role THEN 'director signed'
        ELSE 'director required'
    END AS reason
FROM expenses e LEFT JOIN policies p ON e.policy=p.policy AND e.category=p.category WHERE e.team='A'
), corrected_result AS (
SELECT e.*, p.threshold, p.required_role,
    CASE
        WHEN p.threshold IS NULL OR NULLIF(TRIM(p.required_role), '') IS NULL OR amount IS NULL OR amount < 0 THEN 'REVIEW'
        WHEN amount > threshold AND COALESCE(signer,'') <> required_role THEN 'HOLD'
        ELSE 'CLEAR'
    END AS decision,
    CASE
        WHEN p.threshold IS NULL OR NULLIF(TRIM(p.required_role), '') IS NULL OR amount IS NULL OR amount < 0 THEN 'missing or invalid input'
        WHEN amount <= threshold THEN 'at or below limit'
        WHEN signer = required_role THEN 'director signed'
        ELSE 'director required'
    END AS reason
FROM expenses e LEFT JOIN policies p ON e.policy=p.policy AND e.category=p.category WHERE e.team='A'
)
SELECT 'before' AS revision, team, eid, decision, reason FROM previous_result
UNION ALL
SELECT 'after' AS revision, team, eid, decision, reason FROM corrected_result
ORDER BY revision DESC, team, eid;
