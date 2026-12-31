-- 検索語が上限の5個なら両関数が真を返すか調べる
SELECT
    search_word('a b c d e', 'a', 'b', 'c', 'd', 'e') AS w,
    search_substring('a b c d e', 'a', 'b', 'c', 'd', 'e') AS s;
