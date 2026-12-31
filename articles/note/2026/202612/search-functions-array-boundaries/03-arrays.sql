-- 同じ配列要素に2語がそろうかと、別々の呼び出しを比較する
SELECT
    id, events,
    search_word(events, 'disk', 'error') AS w,
    search_substring(events, 'disk', 'error') AS s,
    search_word(events, 'disk')
        AND search_word(events, 'error') AS w_split,
    search_substring(events, 'disk')
        AND search_substring(events, 'error') AS s_split
FROM VALUES
    (1, array('disk', 'error')),
    (2, array('disk error', 'ok')),
    (3, array('disk errors', 'ok'))
AS t(id, events)
ORDER BY id;
