-- base  除外側に2と4とNULLを置く
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT 'A' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x)
UNION ALL
SELECT 'B' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x WHERE customer_id IS NOT NULL)
UNION ALL
SELECT 'C' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id = c.customer_id)
UNION ALL
SELECT 'D' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id = x.customer_id
UNION ALL
SELECT 'E' AS method, c.row_id, c.customer_id FROM c
LEFT JOIN x ON c.customer_id = x.customer_id WHERE x.hit IS NULL
UNION ALL
SELECT 'F' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id <=> c.customer_id)
UNION ALL
SELECT 'G' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id <=> x.customer_id
ORDER BY method, row_id;

-- empty  除外側を空にする
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    SELECT CAST(NULL AS INT), 1 WHERE FALSE
)
SELECT 'A' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x)
UNION ALL
SELECT 'B' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x WHERE customer_id IS NOT NULL)
UNION ALL
SELECT 'C' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id = c.customer_id)
UNION ALL
SELECT 'D' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id = x.customer_id
UNION ALL
SELECT 'E' AS method, c.row_id, c.customer_id FROM c
LEFT JOIN x ON c.customer_id = x.customer_id WHERE x.hit IS NULL
UNION ALL
SELECT 'F' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id <=> c.customer_id)
UNION ALL
SELECT 'G' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id <=> x.customer_id
ORDER BY method, row_id;

-- null_only  除外側をNULLだけにする
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (CAST(NULL AS INT),1)
)
SELECT 'A' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x)
UNION ALL
SELECT 'B' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x WHERE customer_id IS NOT NULL)
UNION ALL
SELECT 'C' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id = c.customer_id)
UNION ALL
SELECT 'D' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id = x.customer_id
UNION ALL
SELECT 'E' AS method, c.row_id, c.customer_id FROM c
LEFT JOIN x ON c.customer_id = x.customer_id WHERE x.hit IS NULL
UNION ALL
SELECT 'F' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id <=> c.customer_id)
UNION ALL
SELECT 'G' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id <=> x.customer_id
ORDER BY method, row_id;

-- duplicate  除外側で2を重複させる
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1), (2,1)
)
SELECT 'A' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x)
UNION ALL
SELECT 'B' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x WHERE customer_id IS NOT NULL)
UNION ALL
SELECT 'C' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id = c.customer_id)
UNION ALL
SELECT 'D' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id = x.customer_id
UNION ALL
SELECT 'E' AS method, c.row_id, c.customer_id FROM c
LEFT JOIN x ON c.customer_id = x.customer_id WHERE x.hit IS NULL
UNION ALL
SELECT 'F' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id <=> c.customer_id)
UNION ALL
SELECT 'G' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id <=> x.customer_id
ORDER BY method, row_id;

-- left_known  顧客側のNULLを先に取り除く
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k) WHERE k IS NOT NULL
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT 'A' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x)
UNION ALL
SELECT 'B' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x WHERE customer_id IS NOT NULL)
UNION ALL
SELECT 'C' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id = c.customer_id)
UNION ALL
SELECT 'D' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id = x.customer_id
UNION ALL
SELECT 'E' AS method, c.row_id, c.customer_id FROM c
LEFT JOIN x ON c.customer_id = x.customer_id WHERE x.hit IS NULL
UNION ALL
SELECT 'F' AS method, c.row_id, c.customer_id FROM c
WHERE NOT EXISTS (SELECT 1 FROM x WHERE x.customer_id <=> c.customer_id)
UNION ALL
SELECT 'G' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id <=> x.customer_id
ORDER BY method, row_id;

-- predicate  WHEREで落ちる前の判定を表示する
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT row_id, customer_id,
    customer_id NOT IN (SELECT customer_id FROM x) AS subquery_result,
    customer_id NOT IN (2,4,CAST(NULL AS INT)) AS list_result,
    customer_id NOT IN (SELECT customer_id FROM x WHERE customer_id IS NOT NULL) AS clean_result
FROM c ORDER BY row_id;

-- marker  NULL安全等価で未一致を判定する列を変える
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT 'bad' AS method, c.row_id, c.customer_id FROM c
LEFT JOIN x ON c.customer_id <=> x.customer_id WHERE x.customer_id IS NULL
UNION ALL
SELECT 'good' AS method, c.row_id, c.customer_id FROM c
LEFT JOIN x ON c.customer_id <=> x.customer_id WHERE x.hit IS NULL
ORDER BY method, row_id;

-- plan_a  Aの実行計画を見る
EXPLAIN FORMATTED
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT 'A' AS method, c.row_id, c.customer_id FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x);

-- plan_d  Dの実行計画を見る
EXPLAIN FORMATTED
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT 'D' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id = x.customer_id;

-- plan_g  Gの実行計画を見る
EXPLAIN FORMATTED
WITH c(row_id, customer_id) AS (
    SELECT * FROM VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2) AS v(r,k)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT 'G' AS method, c.row_id, c.customer_id FROM c
LEFT ANTI JOIN x ON c.customer_id <=> x.customer_id;
