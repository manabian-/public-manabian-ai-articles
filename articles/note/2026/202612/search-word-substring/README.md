# Databricks SQL の search_word で data を検索すると、database と data-engineering はヒットする？

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks で実行した結果をもとに執筆しました。Claude Code による技術査読は未完了です。

「data を含む問い合わせを抽出してほしい」。この依頼を受けたとき、database や metadata も件数に含めますか。

Databricks で同じ8行に対して試すと、`LIKE '%data%'` は5件、`search_word(txt, 'data')` は3件でした。差の2件が database と metadata です。ハイフンでつないだ data-engineering は両方に含まれました。

## 8行の判定をそのまま見る

2026年12月29日、AWS の Databricks Serverless Notebook Job から SQL を実行しました。Spark は 4.2.0、`current_version()` の Runtime 表示は `19.19.x-aarch64-photon-scala2.13` です。公式の両検索関数の適用先には Databricks SQL と Databricks Runtime 19 が挙がっています。

文字列の照合順序は `collation(txt)` で全行 UTF8_BINARY と確認しました。以下の SQL はテーブルを作らずに試せます。WHERE で絞ると NULL と false が両方消えるので、まずは SELECT の列に判定結果を並べます。

```sql
SELECT
    id, txt,
    txt LIKE '%data%' AS lk,
    txt ILIKE '%data%' AS il,
    contains(txt, 'data') AS ct,
    search_word(txt, 'data') AS w,
    search_substring(txt, 'data') AS s,
    search_word(txt, 'data', case => 'insensitive') AS wi,
    search_substring(txt, 'data', case => 'insensitive') AS si
FROM VALUES
    (1, 'data'), (2, 'database'), (3, 'big data'),
    (4, 'Data'), (5, 'metadata'), (6, 'data-engineering'),
    (7, CAST(NULL AS STRING)), (8, '')
AS t(id, txt)
ORDER BY id;
```

表の W は search_word、S は search_substring、末尾の i は `case => 'insensitive'` の指定です。T は true、F は false、N は SQL の NULL を表します。

![ID / 文字列 / LIKE / ILIKE / contains / W / S / Wi / Si](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/search-word-substring/images/table-01.png)

W と S は既定で大文字と小文字を区別します。ID 4 の Data が大文字小文字の違いを、ID 7 と 8 が欠損と空文字列の違いを示しています。ID 7 は一致するかどうかが不明で、ID 8 には検索語が含まれていません。例えば NOT で条件を反転させても、ID 7 の判定は NULL のままです。

事前に予想した一致件数と、実際に true が返った行を照合しました。

![条件 / 期待件数 / 実測件数 / 一致した ID](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/search-word-substring/images/table-02.png)

大文字小文字を無視して単語を探すなら Wi です。ILIKE は database と metadata にも一致するので、今回の Wi より2件多くなりました。

## ハイフンとアンダースコアで何が変わるか

公式仕様によると、search_word は検索語に一致する連続した文字列の両端が単語境界かを調べます。境界は Unicode UAX #29 に基づく ICU の単語分割で、対象文字列の文脈に応じて決まります。UAX #29 のハイフンの説明を踏まえ、ASCII のハイフンの手前で data が終わると予想しました。

```sql
SELECT
    id, txt,
    search_word(txt, 'data') AS w,
    search_substring(txt, 'data') AS s
FROM VALUES
    (1, 'data engineering'), (2, 'data-engineering'),
    (3, 'data,engineering'), (4, 'data!'),
    (5, 'data.engineering'), (6, 'data_engineering')
AS t(id, txt)
ORDER BY id;
```

![文字列 / W / S](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/search-word-substring/images/table-03.png)

ハイフンをアンダースコアに替えただけで、単語一致の判定が true から false に変わりました。ログのエラー名や製品コードを検索するときは、実際の区切り文字を含む例で確認しておくと安心です。

## big と data を両方探す場合

```sql
SELECT
    id, txt,
    search_word(txt, 'big', 'data') AS w_and,
    search_word(txt, 'big data') AS w_phrase,
    search_substring(txt, 'big', 'data') AS s_and,
    search_substring(txt, 'big data') AS s_phrase
FROM VALUES
    (1, 'big data'), (2, 'data big'), (3, 'big open data'),
    (4, 'big database'), (5, 'data')
AS t(id, txt)
ORDER BY id;
```

![文字列 / W 両語 / W 連続 / S 両語 / S 連続](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/search-word-substring/images/table-04.png)

検索語を別々の引数にすると、同じ文字列の中に両方が必要です。順番や距離は問いません。1つの引数にまとめた `'big data'` では、空白も含めて連続する文字列を探します。

big database では、S の両語と連続がどちらも true でした。S は data のすぐ後に base が続いても一致します。W は data の末尾に単語境界が必要なので、どちらも false です。

どちらの関数でも検索語には最大5個の STRING 定数式を指定できます。

## 日本語の「データ」でも試す

```sql
SELECT
    id, txt,
    search_word(txt, 'データ') AS w,
    search_substring(txt, 'データ') AS s
FROM VALUES
    (1, 'データ'), (2, 'データ 分析'), (3, 'データ、分析'),
    (4, 'データベース'), (5, 'データ分析'), (6, 'メタデータ')
AS t(id, txt)
ORDER BY id;
```

![文字列 / W / S](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/search-word-substring/images/table-05.png)

「データ分析」は空白なしでも単語一致し、「データベース」と「メタデータ」は部分一致だけでした。この6例から日本語全体の分割規則を断定することはできません。製品名や略語は自分の検索対象に近い語で試すのが確実です。

## LIKE を書き換えるときの落とし穴

```sql
SELECT
    txt, txt LIKE '%data%' AS lk,
    search_substring(txt, '%data%') AS literal_percent
FROM VALUES ('data'), ('%data%') AS t(txt)
ORDER BY txt;
```

LIKE はこの2行に一致しました。`search_substring(txt, '%data%')` が拾ったのは、パーセント記号を実際に含む1行だけです。前後の % を残したまま機械的に書き換えると、検索対象が変わります。

次の SQL はエラーを再現するためのものです。単独で実行してください。

```sql
SELECT search_word('data!', '!!!') AS invalid_pattern;
```

実際に `SEARCH_INVALID_WORD_PATTERN` が返りました。search_word は記号だけで語を含まないパターンを受け付けません。記号そのものを探す用途には search_substring が適しています。

## 検索対象と検索速度を分けて考える

2026年12月17日に一般提供となった Search optimization は、Unity Catalog の管理テーブルで、一致し得ないファイルの読み取りを省く仕組みです。既存の LIKE、ILIKE、contains も条件を満たせば対象になります。

SUBSTRING モードでは、リテラル部分が5文字以上という条件があります。今回の data は4文字です。さらに、今回は VALUES だけで判定結果を調べたので、最適化の設定変更も性能測定もしていません。

既存の列に適用する前には照合順序も確認してください。公式仕様では両検索関数とも UTF8_BINARY 以外の STRING を無視します。insensitive は比較の規則を変える指定で、入力の照合順序に関する制約は残ります。

実務で最初に決めたいのは、database を検索結果に含めるかどうかです。部分一致なら contains や search_substring、独立した語なら search_word、ワイルドカードを使ったパターンなら LIKE と、探したい例に合わせて選べます。

## 参考資料

[Databricks 2026年12月のリリースノート](https://docs.databricks.com/aws/en/release-notes/product/2026/december#search-optimization-is-now-generally-available)

[Databricks Blog の全文検索記事](https://www.databricks.com/blog/accelerating-full-text-search-lakehouse-search-optimization)

[search_word](https://docs.databricks.com/aws/en/sql/language-manual/functions/search_word)

[search_substring](https://docs.databricks.com/aws/en/sql/language-manual/functions/search_substring)

[LIKE](https://docs.databricks.com/aws/en/sql/language-manual/functions/like)

[ILIKE](https://docs.databricks.com/aws/en/sql/language-manual/functions/ilike)

[contains](https://docs.databricks.com/aws/en/sql/language-manual/functions/contains)

[Unity Catalog 管理テーブルの Search optimization](https://docs.databricks.com/aws/en/optimizations/search-optimization)

[Unicode UAX #29 のハイフンの扱い](https://www.unicode.org/reports/tr29/#Hyphens)

#Databricks #SQL #全文検索 #データエンジニアリング #Unicode
