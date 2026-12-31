-- ログ6件で単語一致2件と部分一致4件を見比べる
SELECT
    id, msg, collation(msg) AS coll,
    search_word(msg, 'error') AS w,
    search_substring(msg, 'error') AS s,
    search_word(msg, 'error', case => 'insensitive') AS wi,
    search_substring(msg, 'error', case => 'insensitive') AS si,
    msg LIKE '%error%' AS lk,
    msg ILIKE '%error%' AS il,
    contains(msg, 'error') AS ct,
    search_substring(msg, '') AS empty_term
FROM VALUES
    (1, 'error'), (2, 'errors'), (3, 'ERROR'),
    (4, 'disk error detected'), (5, 'noerror'),
    (6, CAST(NULL AS STRING))
AS t(id, msg)
ORDER BY id;
