# parse_json の結果を explode するとエラーになる原因と2つの解決方法

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks SQL で注文の明細を展開し、エラーを解消した後に数量の合計まで合うかを調べました。

[Databricks Knowledge Base のエラー事例](https://kb.databricks.com/dbsql/using-parse_json-and-explode-to-flatten-data-returns-datatype_mismatchunexpected_input_type-error)

KB で紹介された型エラーと2つの SQL 例（`CAST` 後の `explode` と `variant_explode`）をもとに、入力を注文データに置き換えました。展開結果が0行になる条件と数量の合計は、今回独自に調べた項目です。

## この記事の全体像

JSON の中身が配列なのに、なぜ `explode` が失敗するのでしょうか。今回渡した式の SQL 型は `VARIANT` でした。`ARRAY<VARIANT>` に変換してから展開する方法と、`variant_explode` で直接展開する方法で解消できました。

追加で、2件目の数量を数値の `3` から文字列の `"3"` に変えました。どちらの方法でも数量を取り出すときに INT に変換すれば合計は5です。一方、`from_json` で数量を INT と指定すると、**同じ2行でも合計は2** になりました。

![数量が数値と文字列の混在する2行では、variant_get の合計は5、from_json で INT を指定すると2になった](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/35d32d10a46b1c099a0ddf593a49e62ccfc7f8eb/articles/note/2027/202701/variant-items-types/images/01-overview.png)

## 配列なのに展開できない理由

2027年1月1日（日本時間）、AI エージェントが AWS の Serverless SQL Warehouse で各 SQL を個別に実行しました。SQL バージョンは 2026.49 です。実行には[ウェアハウスの CAN USE 相当の権限](https://docs.databricks.com/aws/en/security/auth/access-control)が必要です。入力はすべて合成データで、テーブルは作成していません。

次の SQL の WITH 句を残し、`SELECT typeof(v)` から末尾の `FROM src;` までを、後述する各例の SQL に差し替えてください。

```sql
WITH t(raw) AS (
    SELECT '{"items":[{"id":1,"qty":2},{"id":2,"qty":3}]}'
),
src AS (
    SELECT raw, variant_get(parse_json(raw), '$.items') AS v FROM t
)
SELECT typeof(v), schema_of_variant(v), v IS NULL, is_variant_null(v),
    to_json(try_variant_get(parse_json(raw), '$.items', 'ARRAY<VARIANT>')),
    to_json(from_json(raw, 'items ARRAY<STRUCT<id:INT,qty:INT>>').items)
FROM src;
```

先頭2列の実測は `variant` と `ARRAY<OBJECT<id: BIGINT, qty: BIGINT>>` でした。前者は SQL 式の型、後者はその値の内部構造です。

```sql
SELECT e.col FROM src, LATERAL explode(v) AS e;
```

この SELECT は予想どおり `DATATYPE_MISMATCH.UNEXPECTED_INPUT_TYPE`（SQLSTATE 42K09）で失敗しました。[explode の仕様](https://docs.databricks.com/aws/en/sql/language-manual/functions/explode)が受け付けるのは ARRAY と MAP です。今回の失敗は引数の型で説明できます。

## 方法1　配列に変換してから展開する

```sql
SELECT to_json(e.col), variant_get(e.col, '$.qty', 'INT') AS qty,
    sum(variant_get(e.col, '$.qty', 'INT')) OVER () AS total
FROM src, LATERAL explode(CAST(v AS ARRAY<VARIANT>)) AS e;
```

2行に展開でき、数量は2と3でした。`total` は全行の合計5が各行に表示されます。この列をさらに足すと二重計上になります。

この後の例も含めて、入力は毎回1注文分です。`OVER ()` は展開した全行を集計します。複数注文で注文別に集計するなら、明細の `id` とは別に注文キーを残し、`PARTITION BY` や `GROUP BY` に指定してください。0行になった注文を見落とさないよう元の注文一覧とも照合します。複数注文での集計は今回試していません。

## 方法2　VARIANT のまま位置やキーを取り出す

```sql
SELECT e.pos, e.key, to_json(e.value),
    variant_get(e.value, '$.qty', 'INT') AS qty,
    sum(variant_get(e.value, '$.qty', 'INT')) OVER () AS total
FROM src, LATERAL variant_explode(v) AS e
ORDER BY e.pos;
```

こちらも2行で合計5でした。配列位置は0、1、キーはいずれも NULL です。方法1の通常の `explode` は位置を返しません。

## 0行になった理由を調べる

先頭の SQL の入力を次のように変えました。7番では文字列リテラルを `CAST(NULL AS STRING)` に置き換えます。対照として、読み込む時点でスキーマを指定した場合も調べました。

```sql
SELECT e.col.id, e.col.qty, sum(e.col.qty) OVER () AS total
FROM src, LATERAL explode(
    from_json(raw, 'items ARRAY<STRUCT<id:INT,qty:INT>>').items
) AS e;
```

| 入力 | 方法1 | 方法2 | from_json |
|---|---|---|---|
| 1 先ほどの配列 | 2行 | 2行 | 2行 |
| 2 `{"items":[]}` | 0行 | 0行 | 0行 |
| 3 `{}` | 0行 | 0行 | 0行 |
| 4 `{"items":null}` | 0行 | 0行 | 0行 |
| 5 `{"items":{"a":1,"b":2}}` | 変換失敗 | 2行 | 0行 |
| 6 `{"items":123}` | 変換失敗 | 0行 | 0行 |
| 7 SQL NULL | 0行 | 0行 | 0行 |

空配列が0行、方法2でオブジェクトが2行、数値が0行という予想に一致しました。5番で方法2が返したのはキー a と b、値1と2で、数量はどちらも NULL でした。注文が2件あるとは判断できません。

方法1で5番と6番は `INVALID_VARIANT_CAST`（SQLSTATE 22023）になりました。冒頭の `try_variant_get` で配列型を指定した結果は両方とも SQL NULL です。変換失敗を記録したい場合は、変換前の値も残す必要があります。

2番の内部構造は `ARRAY<VOID>` でした。3番と7番は `v IS NULL` が TRUE でした。両者を区別するには元の raw も確認します。4番では `v IS NULL` が FALSE、`is_variant_null(v)` が TRUE でした。

追加で、次の SQL を使って展開直前の配列を調べました。

```sql
SELECT CAST(v AS ARRAY<VARIANT>) IS NULL,
    to_json(CAST(v AS ARRAY<VARIANT>))
FROM src;
```

2番は FALSE と `[]`、4番は TRUE と SQL NULL でした。展開後にはどちらも0行になり、この違いは残りません。

## 数量の合計が変わったのはどの行か

最後に、入力だけを次の文字列に変更しました。

```json
{"items":[{"id":1,"qty":2},{"id":2,"qty":"3"}]}
```

| 方法 | id が1の数量 | id が2の数量 | 合計 |
|---|---|---|---|
| 配列に変換後、数量を INT で取得 | 2 | 3 | 5 |
| variant_explode 後、数量を INT で取得 | 2 | 3 | 5 |
| from_json で qty を INT に指定 | 2 | NULL | 2 |

今回の `from_json` は既定の PERMISSIVE モードです。2行目の id は残り、数量だけが NULL になっていました。SUM の対象になったのは1行目の数量だけです。数値に変換できない別の文字列や異なるモードは試していません。

[variant_get の仕様](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_get)では、指定した型に変換できない場合はエラーになります。文字列なら何でも数量として読めるわけではありません。

方法1ではオブジェクトや数値を配列へ変換する段階でエラーになりましたが、欠損や JSON null は0行のまま通ります。方法2の数値、`from_json` のオブジェクトと数値、全方式の SQL NULL もエラーなしで0行になりました。原因を区別するには配列への変換前の `v` と元の `raw` を確認してください。配列の位置やオブジェクトのキーも確認したいなら方法2を選べます。注文数量のような必須項目では、展開した行数に加えて、数量が NULL の件数と合計を照合するのがおすすめです。

## 適用範囲と参考資料

KB の最終公開日は2026年8月14日です。以下の公式リファレンスは2026年12月23日更新、2027年1月1日参照です。`variant_get` と `variant_explode` の対象は Databricks SQL と Databricks Runtime 15.3 以降です。該当関数に Preview の記載はなく、今回は SQL Warehouse でのみ検証しました。

- [parse_json](https://docs.databricks.com/aws/en/sql/language-manual/functions/parse_json)
- [variant_get](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_get)
- [variant_explode](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_explode)
- [from_json](https://docs.databricks.com/aws/en/sql/language-manual/functions/from_json)
- [try_variant_get](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_variant_get)
- [is_variant_null](https://docs.databricks.com/aws/en/sql/language-manual/functions/is_variant_null)
- [schema_of_variant](https://docs.databricks.com/aws/en/sql/language-manual/functions/schema_of_variant)

#Databricks #DatabricksSQL #JSON #データ品質 #SQL
