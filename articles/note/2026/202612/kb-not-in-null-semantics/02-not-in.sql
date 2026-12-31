-- isolated
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT row_id, customer_id NOT IN (SELECT customer_id FROM x) AS result
FROM c ORDER BY row_id;

-- null_check
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT row_id, (customer_id NOT IN (SELECT customer_id FROM x)) IS NULL AS is_unknown
FROM c ORDER BY row_id;

-- logic
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT row_id,
    CASE
        WHEN NOT EXISTS (SELECT 1 FROM x) THEN TRUE
        WHEN EXISTS (SELECT 1 FROM x WHERE x.customer_id = c.customer_id) THEN FALSE
        WHEN c.customer_id IS NULL OR EXISTS (SELECT 1 FROM x WHERE x.customer_id IS NULL) THEN NULL
        ELSE TRUE
    END AS logical_result
FROM c ORDER BY row_id;

-- extended
EXPLAIN EXTENDED
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT 'A' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x);
