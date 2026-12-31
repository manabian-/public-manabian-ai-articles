-- 部分文字列6個で SEARCH_TOO_MANY_NEEDLES を確認する
SELECT search_substring('a b c d e f', 'a', 'b', 'c', 'd', 'e', 'f') AS result;
