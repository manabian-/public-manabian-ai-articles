-- outer_totals
WITH src(source_id, raw) AS (
    VALUES
        (1, '{"departments":[{"id":1,"sales":100},{"id":2,"sales":200}]}'),
        (2, '{"departments":[{"id":3,"sales":300}]}'),
        (3, '{"departments":[]}'),
        (4, '{"departments":null}'),
        (5, '{}'),
        (6, '{"departments":"invalid"}'),
        (7, CAST(NULL AS STRING))
), parsed AS (
    SELECT source_id, raw, parse_json(raw) AS doc FROM src
), items AS (
    SELECT *, doc:departments AS deps FROM parsed
)
SELECT
    count(*) AS row_count,
    count_if(x.pos IS NOT NULL AND x.key IS NULL) AS element_count,
    count(x.value:id::INT) AS id_count,
    sum(x.value:sales::INT) AS total_sales
FROM items, LATERAL variant_explode_outer(deps) AS x;

-- object_missing_id
WITH items AS (
    SELECT parse_json(raw):departments AS deps
    FROM VALUES
        ('{"departments":{"id":9,"sales":900}}'),
        ('{"departments":[{"sales":400}]}')
    AS v(raw)
)
SELECT
    count(*) AS row_count,
    count_if(x.pos IS NOT NULL AND x.key IS NULL) AS element_count,
    count(x.value:id::INT) AS id_count,
    sum(x.value:sales::INT) AS total_sales
FROM items, LATERAL variant_explode_outer(deps) AS x;

-- actual_null
WITH items AS (SELECT parse_json('[null]') AS deps)
SELECT
    count(*) AS row_count,
    count_if(x.pos IS NOT NULL AND x.key IS NULL) AS element_count,
    count(x.value:id::INT) AS id_count,
    sum(x.value:sales::INT) AS total_sales
FROM items, LATERAL variant_explode_outer(deps) AS x;
