-- ANSI_MODE=true で各文を個別に実行。失敗試験は意図的に例外が発生します。
SET ANSI_MODE;
SELECT current_version().dbsql_version;

-- cast_text 文字列を整数に変換する（失敗試験）
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
)
SELECT CAST(raw_amount AS INT) FROM src WHERE id=3;

-- cast_range 整数の上限を超えた文字列を変換する（失敗試験）
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
)
SELECT CAST(raw_amount AS INT) FROM src WHERE id=5;

-- cast_all 全件を整数に変換する（失敗試験）
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
)
SELECT CAST(raw_amount AS INT) FROM src ORDER BY id;

-- try_cast 整数化した値を全件表示する
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT id,amount FROM rated ORDER BY id;

-- divide_zero 数量0で割る（失敗試験）
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT amount / quantity FROM rated WHERE id=2;

-- try_divide ゼロ除算と欠損を含む単価を計算する
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT id,unit_price FROM rated ORDER BY id;

-- int_overflow 整数上限に1を足す（失敗試験）
SELECT CAST(2147483647 AS INT) + 1;

-- try_add 加算の失敗をNULLで返す
SELECT TRY_ADD(CAST(2147483647 AS INT),1);

-- quality 欠損・形式・範囲・数量の問題を区別する
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT id,raw_amount,quantity,amount,unit_price,
    CASE
        WHEN raw_amount IS NULL THEN 'missing'
        WHEN amount IS NULL AND TRY_CAST(raw_amount AS BIGINT) IS NOT NULL THEN 'out_of_int'
        WHEN amount IS NULL THEN 'invalid'
        WHEN quantity=0 THEN 'zero_quantity'
        ELSE 'ok'
    END AS quality
FROM rated ORDER BY id;

-- average NULLを除外した平均と0で補った平均を比較する
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT COUNT(*),COUNT(amount),SUM(amount),COUNT_IF(raw_amount IS NULL),
    COUNT_IF(raw_amount IS NOT NULL AND amount IS NULL),
    COUNT(unit_price),SUM(unit_price),AVG(amount),AVG(COALESCE(amount,0)),
    AVG(unit_price),AVG(COALESCE(unit_price,0))
FROM rated;

-- quality_fixed
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT id,raw_amount,quantity,amount,unit_price,
    CASE
        WHEN raw_amount IS NULL THEN 'missing'
        WHEN amount IS NULL AND TRY_CAST(raw_amount AS BIGINT) IS NOT NULL THEN 'out_of_int'
        WHEN amount IS NULL THEN 'invalid'
        WHEN quantity IS NULL THEN 'missing_quantity'
        WHEN quantity=0 THEN 'zero_quantity'
        ELSE 'ok'
    END AS quality
FROM rated ORDER BY id;

-- quantity_null_old
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2),(7,'100',NULL)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT id,raw_amount,quantity,amount,unit_price,
    CASE
        WHEN raw_amount IS NULL THEN 'missing'
        WHEN amount IS NULL AND TRY_CAST(raw_amount AS BIGINT) IS NOT NULL THEN 'out_of_int'
        WHEN amount IS NULL THEN 'invalid'
        WHEN quantity=0 THEN 'zero_quantity'
        ELSE 'ok'
    END AS quality
FROM rated ORDER BY id;

-- quantity_null_new
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2),(7,'100',NULL)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT id,raw_amount,quantity,amount,unit_price,
    CASE
        WHEN raw_amount IS NULL THEN 'missing'
        WHEN amount IS NULL AND TRY_CAST(raw_amount AS BIGINT) IS NOT NULL THEN 'out_of_int'
        WHEN amount IS NULL THEN 'invalid'
        WHEN quantity IS NULL THEN 'missing_quantity'
        WHEN quantity=0 THEN 'zero_quantity'
        ELSE 'ok'
    END AS quality
FROM rated ORDER BY id;

-- decimal
SELECT TRY_CAST('100.50' AS INT), TRY_CAST('100.50' AS DECIMAL(10,2));

-- average_alias
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT
    COUNT(*) AS n,
    COUNT(amount) AS valid_amount_count,
    SUM(amount) AS amount_sum,
    COUNT_IF(raw_amount IS NULL) AS missing_count,
    COUNT_IF(raw_amount IS NOT NULL AND amount IS NULL) AS failed_count,
    COUNT(unit_price) AS valid_price_count,
    SUM(unit_price) AS price_sum,
    AVG(amount) AS avg_amount,
    AVG(COALESCE(amount,0)) AS avg_amount_all,
    AVG(unit_price) AS avg_price,
    AVG(COALESCE(unit_price,0)) AS avg_price_all,
    AVG(CASE WHEN raw_amount IS NOT NULL THEN COALESCE(amount,0) END) AS avg_known
FROM rated;
