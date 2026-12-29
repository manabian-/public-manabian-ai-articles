# Databricks で JSON の null は何件に数えられる？ VARIANT のまま欠損を見分ける

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks で実行した結果をもとに執筆しました。Claude Code による技術査読は未完了です。

受信した JSON に `{"value":null}` と `{}` が混ざっていました。「送信側が明示的に null を入れた件数」と「キー自体を送らなかった件数」を別々に報告したいとき、どこで判定しますか。

今回の9行では、抽出した値をそのまま数えると5件、STRING に変換して数えると4件でした。差の1件は、明示的に書かれた JSON の null です。**型変換の前に、元の入力、文書全体、抽出した値の順で確認する**と、この違いを残せます。

## 合成データ9行で試す

2026年12月29日、AWS の Databricks Serverless Notebook Job で SQL を実行しました。Spark は 4.2.0、Runtime の表示は `19.19.x-aarch64-photon-scala2.13` です。対象関数の公式リファレンスは Databricks SQL と Runtime 15.3 以上を挙げ、VARIANT の利用ガイドは 15.4 LTS 以降を案内しています。ここではこの実行環境での結果を扱います。

Databricks Answers の JSON 取り込み解説をきっかけに、受信後の文字列をどう扱うかに絞りました。REST API や取り込み処理は試していません。同名の一時ビューがない新しいセッションで、次の SQL を順に実行してください。

```sql
CREATE OR REPLACE TEMP VIEW v_json_null_03 AS
SELECT *
FROM VALUES
    (1, '{"value":100}'),
    (2, '{"value":null}'),
    (3, '{}'),
    (4, '{"value":""}'),
    (5, '{"value":"null"}'),
    (6, 'invalid json'),
    (7, CAST(NULL AS STRING)),
    (8, '{"value":0}'),
    (9, 'null')
AS input_rows(id, json_str);

SELECT * FROM v_json_null_03 ORDER BY id;
```

ID 7 は SQL の NULL、ID 9 は4文字の文字列 `'null'` です。後者は JSON として解析できる文書です。

## 解析に失敗した行を見失わない

```sql
SELECT to_json(parse_json('{"value":100}')) AS parsed;
```

この SQL は `{"value":100}` を返しました。一方、次の1文だけを別セルで実行すると解析エラーになります。

```sql
SELECT parse_json('invalid json');
```

実測したエラーは `MALFORMED_RECORD_IN_PARSING.WITHOUT_SUGGESTION` です。検証用 Notebook ではこの解析エラーを記録してから次に進みました。

公式仕様では、`try_parse_json` は解析に失敗すると SQL NULL を返します。元の列を捨てると、入力自体が NULL だった行と区別できません。ここでは元の文字列と解析結果を両方残します。

```sql
CREATE OR REPLACE TEMP VIEW v_json_probe_03 AS
WITH parsed AS (
    SELECT id, json_str, try_parse_json(json_str) AS doc
    FROM v_json_null_03
)
SELECT id, json_str, doc, doc:value AS v,
    CAST(doc:value AS STRING) AS txt,
    try_variant_get(doc, '$.value', 'BIGINT') AS n
FROM parsed;
```

`doc` は文書全体、`v` は value キーを取り出した VARIANT です。比較のために STRING の `txt` と BIGINT の `n` も作りました。公式仕様では `try_variant_get` は指定したパスが見つからない場合や変換できない場合に NULL を返します。

## 同じ null に見える3行を比べる

```sql
SELECT id,
    json_str IS NULL AS input_null,
    doc IS NULL AS doc_sql,
    is_variant_null(doc) AS doc_json,
    to_json(v) AS serialized,
    v IS NULL AS value_sql,
    is_variant_null(v) AS value_json,
    schema_of_variant(v) AS value_type,
    txt, n
FROM v_json_probe_03
ORDER BY id;
```

次は9行の結果から、ID 2、3、9 の判定だけを抜き出したものです。真を T、偽を F としました。

![ID / is_variant_null(doc) / v IS NULL / is_variant_null(v)](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/variant-json-null/images/table-01.png)

ID 2 は value キーに null が格納されています。公式仕様どおり、`is_variant_null(v)` が真になり、`v IS NULL` は偽です。ID 3 はキーがなく、抽出結果は SQL NULL です。

ID 9 は文書全体が JSON の null です。value キーを取り出した後だけを見ると、ID 3 と同じ判定になります。文書に対する `is_variant_null(doc)` が区別の決め手です。

ID 6 と 7 はどちらも `doc IS NULL` が真でした。この2件のうち、`json_str IS NULL` が真になるのは ID 7 だけです。

## COUNT が5件から4件、さらに2件に減る理由

```sql
SELECT count(*) AS rows_all, count(v) AS variants,
    count(txt) AS strings, count(n) AS numbers
FROM v_json_probe_03;
```

![式 / 期待件数 / 実測件数 / 数えた ID](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/variant-json-null/images/table-02.png)

COUNT(列) は SQL NULL を数えません。ID 2 の JSON null は VARIANT のままなら1件に含まれますが、STRING に変換すると SQL NULL になりました。

ID 4 の空文字列と ID 5 の文字列 `"null"` は STRING に変換しても残ります。どちらも BIGINT への変換では NULL になりました。ID 8 の数値 0 は最後まで有効な1件です。

## 正常値を含めた8種類に分類する

今回は整数の入力を想定し、`schema_of_variant(v)` が BIGINT で、整数値を取得できた行を VALID_NUMBER とします。数値に見える文字列まで有効にしないために、元の型も調べます。

```sql
SELECT id, CASE
    WHEN json_str IS NULL THEN 'SQL_NULL'
    WHEN doc IS NULL THEN 'INVALID_JSON'
    WHEN is_variant_null(doc) THEN 'ROOT_JSON_NULL'
    WHEN v IS NULL THEN 'MISSING_KEY'
    WHEN is_variant_null(v) THEN 'JSON_NULL'
    WHEN txt = '' THEN 'EMPTY_STRING'
    WHEN txt = 'null' THEN 'STRING_NULL'
    WHEN schema_of_variant(v) = 'BIGINT' AND n IS NOT NULL
        THEN 'VALID_NUMBER'
    ELSE 'OTHER'
END AS quality
FROM v_json_probe_03
ORDER BY id;
```

![ID / 期待分類 / 実測分類](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/variant-json-null/images/table-03.png)

9行すべてが期待どおりでした。ID 1 は100、ID 8 は0です。欠損値を一律に0へ置き換えると、ID 8 のように実際に0が届いた行と区別できなくなります。

この CASE 式では、文書の形を value キーのあるオブジェクト、空オブジェクト、JSON null に限定して考えています。配列や別のスカラー値を受け取る場合は、キーの欠落と決める前に文書の型を確認してください。小数、桁あふれ、数値の文字列、重複キーの扱いも今回の検証範囲外です。

最後に、この例で作成した一時ビューだけを削除します。検証用 Notebook では Spark の dropTempView で両方を削除し、残存がないことを確認しました。以下は SQL で同じ後片付けをするための参考例で、この2文は実行していません。

```sql
DROP VIEW v_json_probe_03;
DROP VIEW v_json_null_03;
```

## 実務で残しておきたいもの

集計用の数値列だけを保存すると、今回の9行のうち7行が同じ SQL NULL になります。送信元への問い合わせや再処理の判断に使うなら、数値とは別に分類結果を保存しておくと、明示的な null とキーの欠落を後から数え分けられます。

## 参考資料

[Databricks Answers の REST 経由 JSON 取り込み解説](https://answers.databricks.com/way-ingest-large-semi-structured-json-via-rest)

[is_variant_null](https://docs.databricks.com/aws/en/sql/language-manual/functions/is_variant_null)

[try_parse_json](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_parse_json)

[parse_json](https://docs.databricks.com/aws/en/sql/language-manual/functions/parse_json)

[try_variant_get](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_variant_get)

[Query variant data](https://docs.databricks.com/aws/en/semi-structured/variant)

[schema_of_variant](https://docs.databricks.com/aws/en/sql/language-manual/functions/schema_of_variant)

[VARIANT type](https://docs.databricks.com/aws/en/sql/language-manual/data-types/variant-type)

#Databricks #SQL #JSON #VARIANT #データ品質
