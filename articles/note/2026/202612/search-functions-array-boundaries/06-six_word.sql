-- 単語6個で SEARCH_TOO_MANY_NEEDLES を確認する
SELECT search_word('a b c d e f', 'a', 'b', 'c', 'd', 'e', 'f') AS result;
