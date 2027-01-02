INSERT OVERWRITE TABLE ontop_explorer.demo.decisions BY NAME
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
FROM ontop_explorer.demo.expenses e LEFT JOIN ontop_explorer.demo.policies p ON e.policy=p.policy AND e.category=p.category WHERE e.team='A';
