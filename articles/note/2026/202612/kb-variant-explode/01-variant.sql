-- a_type 型とNULLを区別する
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
SELECT source_id, typeof(doc), typeof(deps), doc IS NULL, deps IS NULL,
    is_variant_null(deps), schema_of_variant(deps)
FROM items ORDER BY source_id;

-- b_explode 正常な配列を直接渡す失敗例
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
SELECT source_id, explode(deps)
FROM items WHERE source_id = 1;

-- c_cast 正常配列だけを固定型に変換する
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
SELECT source_id, d.id, d.sales
FROM items, LATERAL explode(
    variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')
) AS x(d)
WHERE source_id IN (1, 2)
ORDER BY source_id, d.id;

-- d_direct variant_explode で展開する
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
SELECT source_id, x.pos, x.key, x.value:id::INT AS id, x.value:sales::INT AS sales
FROM items, LATERAL variant_explode(deps) AS x
ORDER BY source_id, x.pos;

-- e_outer variant_explode_outer で展開する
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
SELECT source_id, x.pos, x.key, x.value:id::INT AS id, x.value:sales::INT AS sales
FROM items, LATERAL variant_explode_outer(deps) AS x
ORDER BY source_id, x.pos;

-- f_strict スカラーの配列変換で失敗する例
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
SELECT variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')
FROM items WHERE source_id = 6;

-- f_try try_variant_get の結果を行ごとに比較する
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
SELECT source_id, to_json(try_variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')) AS result
FROM items ORDER BY source_id;

-- f_try_rows 型を確定してから展開する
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
SELECT source_id, d.id, d.sales
FROM items, LATERAL explode(try_variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')) AS x(d)
ORDER BY source_id, d.id;

-- g_fixed from_json の結果を行ごとに比較する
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
SELECT source_id, to_json(from_json(raw, 'departments ARRAY<STRUCT<id:INT,sales:INT>>').departments) AS result
FROM items ORDER BY source_id;

-- g_fixed_rows 型を確定してから展開する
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
SELECT source_id, d.id, d.sales
FROM items, LATERAL explode(from_json(raw, 'departments ARRAY<STRUCT<id:INT,sales:INT>>').departments) AS x(d)
ORDER BY source_id, d.id;

-- object オブジェクトのキーと値を確認する
SELECT key, value::INT
FROM variant_explode(parse_json('{"East":100,"West":200}'))
ORDER BY key;
