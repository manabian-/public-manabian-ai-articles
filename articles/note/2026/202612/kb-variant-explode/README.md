# Databricks の VARIANT 型を explode で展開できない理由と解決方法

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL で JSON 内の部門配列を行に展開する方法を検証します。

[公式資料・配列とオブジェクトの展開](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_explode) ／ [外側を保持する展開](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_explode_outer) ／ [型を指定した抽出](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_get)

## この記事の全体像

JSON の中身は配列なのに、なぜ `explode` が失敗するのでしょうか。`parse_json` で読み込んだ配列の SQL 型は VARIANT なので、直接展開するには `variant_explode` を使います。7件の入力から部門が3行、外側を残す方法では計8行になりました。

![JSON など 7件  →  部門別の売上を抽出。配列に型変換 → ARRAY にして explode。variant_explode → 要素 3行　売上合計 600。variant_explode_outer → 要素 3行 ＋ 外側を保持する 5行](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9d2a3d943423103d3c118b37b10c610ad991164b/articles/note/2026/202612/kb-variant-explode/images/01-overview.png)

配列、空配列、欠損など7件から、展開後に残る行と失う行を比較します。

| 入力 | 操作 | 実測 |
|---|---|---|
| 正常な配列を含む1件 | VARIANT をそのまま explode | 型エラー |
| 正常な配列を含む2件 | ARRAY に変換して explode | 部門3行、売上600 |
| 全7件 | variant_explode | 部門3行、売上600 |
| 全7件 | variant_explode_outer | 8行、部門IDがあるのは3行 |

8行をそのまま部門数として数えると、5行多くなります。

## 配列の形と SQL の型を分けて考える

[Knowledge Base の事例](https://kb.databricks.com/dbsql/using-parse_json-and-explode-to-flatten-data-returns-datatype_mismatchunexpected_input_type-error) は、配列を指定しても型エラーになる例を扱っています。調査時の最終公開日は2026年8月14日です。これは機能の提供開始日ではありません。

[通常の explode](https://docs.databricks.com/aws/en/sql/language-manual/functions/explode) の引数は ARRAY または MAP です。`doc:departments` で取り出した値は配列に見えても、SQL の型は VARIANT のままです。公式資料の2つの手段は、処理を分ける位置が違います。

- `variant_get` で ARRAY に変換すれば、その後は通常の `explode` を使えます。
- `variant_explode` はそれ自体がテーブル値関数です。返すのは要素ごとの行なので、もう一度 `explode` を呼ぶ必要はありません。

## 実行環境と入力

2026年12月31日（JST）に、AWS 上の既存の Serverless SQL Warehouse（Databricks SQL 2026.49）で、AIエージェントが Statement Execution API から実行しました。Warehouse を利用できる権限と SQL の実行環境が必要です。以下の SQL は合成データだけで完結し、テーブルを作成しません。

別途、Serverless Jobs（実測のランタイム表記は 19.19.x）でも、同じ11文の出力を照合しました。明細と集計を合わせた16項目は Warehouse と一致しました。Notebook の検証基盤では専用カタログの作成と削除も行いました。以下の追加集計3文は Warehouse だけで実行しています。

AWS の公式関数リファレンスでは、ここで使う VARIANT の展開・抽出関数は Databricks SQL と Databricks Runtime 15.3 以降が対象です。個別の旧 Runtime、他クラウド、Edition 間の違いは検証していません。

まず、部署の配列がある2件に加え、空配列、JSON の null、キー欠損、文字列、SQL NULL を1件ずつ用意します。次の SQL はそのまま実行できます。

```sql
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
```

以降、`FROM items` を含む例は、上の末尾の `SELECT source_id, typeof(doc)` からセミコロンまでを各例で置き換えて、1文ずつ実行します。

## null と欠損は、展開する前に調べる

`typeof(doc)` と `typeof(deps)` の実測は7件とも `variant` でした。次は各判定が真になるかを比較した結果です。

| source_id | 入力 | doc IS NULL | deps IS NULL | is_variant_null(deps) |
|---|---|---|---|---|
| 1・2 | 部門あり | 偽 | 偽 | 偽 |
| 3 | 空配列 | 偽 | 偽 | 偽 |
| 4 | JSON null | 偽 | 偽 | 真 |
| 5 | キー欠損 | 偽 | 真 | 偽 |
| 6 | 文字列 | 偽 | 偽 | 偽 |
| 7 | SQL NULL | 真 | 真 | 偽 |

4 は null という値が JSON 内に存在しています。5 と 7 の区別には抽出前の `doc` が必要です。3 と 6 は NULL の判定だけでは区別できませんが、`schema_of_variant(deps)` はそれぞれ `ARRAY<VOID>` と `STRING` でした。

## 失敗例と2つの展開方法

### 正常な配列でも失敗する

```sql
SELECT source_id, explode(deps)
FROM items WHERE source_id = 1;
```

配列が入っている1番だけでも、KB と同じ `DATATYPE_MISMATCH.UNEXPECTED_INPUT_TYPE`（SQLSTATE `42K09`）になりました。エラーは列の型を調べる段階で起こるため、行を絞っても引数の型は変わりません。

### 部門の型を決めてから展開する

```sql
SELECT source_id, d.id, d.sales
FROM items, LATERAL explode(
    variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')
) AS x(d)
WHERE source_id IN (1, 2)
ORDER BY source_id, d.id;
```

対象を1・2番に限定したこの例は成功しました。ただし、実行計画によらず WHERE が変換より先に評価されると保証するものではありません。型の異なる値が混ざり、失敗を NULL として処理できるなら、後述する `try_variant_get` を使ってください。

出力は `(source_id, id, sales)` の順に `(1,1,100)`、`(1,2,200)`、`(2,3,300)` です。

### VARIANT のまま展開する

```sql
SELECT source_id, x.pos, x.key, x.value:id::INT AS id, x.value:sales::INT AS sales
FROM items, LATERAL variant_explode(deps) AS x
ORDER BY source_id, x.pos;
```

`LATERAL` を使うと、左側の各行の `deps` を関数に渡せます。配列では `pos` が0始まりの位置で、`key` はすべて NULL です。`value` から必要な項目を取り出し、ここで初めて INT に変換しました。

| source_id | pos | id | sales |
|---|---|---|---|
| 1 | 0 | 1 | 100 |
| 1 | 1 | 2 | 200 |
| 2 | 0 | 3 | 300 |

残る5件はそれぞれ0行でした。上の関数名だけを `variant_explode_outer` に変えると、3〜7番がそれぞれ1行ずつ残り、`pos`、`key`、`id`、`sales` はすべて SQL NULL でした。

公式仕様でも、要素のない配列、フィールドのないオブジェクト、スカラーや NULL では外側を残す関数が1行を返します。今回の実測では3行に5行を足した8行で、売上合計は600のままです。

## 型が混ざる場合の落とし穴

6番の文字列 `"invalid"` は JSON としては正しい値です。これを部門の配列に変換するとどうなるでしょうか。

```sql
SELECT variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')
FROM items WHERE source_id = 6;
```

実測は `INVALID_VARIANT_CAST`（SQLSTATE `22023`）でした。先ほどの型エラーとは異なり、指定した型に値を変換できないという失敗です。

```sql
SELECT source_id, to_json(try_variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')) AS result
FROM items ORDER BY source_id;
```

`try_variant_get` なら、この変換失敗を NULL にできます。比較のため、元の文字列から固定スキーマで直接読み取る方法も別に試しました。

```sql
SELECT source_id, to_json(from_json(raw, 'departments ARRAY<STRUCT<id:INT,sales:INT>>').departments) AS result
FROM items ORDER BY source_id;
```

表示用の `to_json` を通すと、どちらも1・2番は元の部門配列、3番は空配列、4〜7番は SQL NULL になりました。変換後の値だけでは6番の型不一致が欠損に紛れます。

それぞれの配列を通常の `explode` に渡した場合も確認しました。

```sql
SELECT source_id, d.id, d.sales
FROM items, LATERAL explode(try_variant_get(doc, '$.departments', 'ARRAY<STRUCT<id:INT,sales:INT>>')) AS x(d)
ORDER BY source_id, d.id;
```

```sql
SELECT source_id, d.id, d.sales
FROM items, LATERAL explode(from_json(raw, 'departments ARRAY<STRUCT<id:INT,sales:INT>>').departments) AS x(d)
ORDER BY source_id, d.id;
```

両方とも期待した部門ID 1、2、3が1件ずつで、売上の合計は600でした。固定スキーマでの結果は今回の構造と既定の読み取り設定での観測です。壊れた JSON 文字列や、配列内の項目が変換できないケースは試していません。

## オブジェクトではキーが残る

次の例だけは単独で実行できます。

```sql
SELECT key, value::INT
FROM variant_explode(parse_json('{"East":100,"West":200}'))
ORDER BY key;
```

期待どおり East は100、West は200でした。オブジェクト内の位置に依存せず、キー順に並べて対応を照合しました。

## 行数と配列の要素数が異なる場合

明細から計算した合計を SQL でも確認します。冒頭の共通部分にこの SELECT を続けます。

```sql
SELECT
    count(*) AS row_count,
    count_if(x.pos IS NOT NULL AND x.key IS NULL) AS element_count,
    count(x.value:id::INT) AS id_count,
    sum(x.value:sales::INT) AS total_sales
FROM items, LATERAL variant_explode_outer(deps) AS x;
```

外側の保持で補われた行は位置が NULL、オブジェクトの各項目にはキーがあります。そこで、位置がありキーのない行を配列要素として数えました。次の3条件で期待値と実測が一致しました。

| 入力 | 行数 | 配列要素 | IDあり | 売上合計 |
|---|---|---|---|---|
| 最初の7件 | 8 | 3 | 3 | 600 |
| オブジェクトとIDのない配列 | 3 | 1 | 0 | 400 |
| null を1つ含む配列 | 1 | 1 | 0 | NULL |

2行目の試験では、共通部分を次の定義に差し替えました。

```sql
WITH items AS (
    SELECT parse_json(raw):departments AS deps
    FROM VALUES
        ('{"departments":{"id":9,"sales":900}}'),
        ('{"departments":[{"sales":400}]}')
    AS v(raw)
)
```

オブジェクトはキーごとに2行に分かれ、各値は数値です。そこからさらに `id` や `sales` を抽出できないので、900は合計に入りません。残る1要素には売上400だけがあり、IDを数えると0件になります。

3行目では `WITH items AS (SELECT parse_json('[null]') AS deps)` を使いました。配列の要素数は1件でも、有効な部門があるとは限りません。配列を前提にするなら、入力の形と必須項目も検査する必要があります。

## まとめ

通常の `explode` で型エラーになる場合、まず `typeof` で引数を調べます。部門の構造が安定していれば、取り込み時に `from_json`、または読み込み済みの VARIANT に `variant_get` を使って、早めに型を決められます。今回の6番では `variant_get` はエラーになり、`from_json` と `try_variant_get` は NULL を返しました。

一方、入力の不備を追跡する用途では、元の JSON や VARIANT と判定列を保持しておくと、配列が空だったのか、値の型が違ったのかを調べられます。親の記録を残すには `variant_explode_outer` が使えますが、結果の行数と部門数を分けて集計してください。

## 参考資料

- [Databricks Knowledge Base「parse_json と explode の型不一致」](https://kb.databricks.com/dbsql/using-parse_json-and-explode-to-flatten-data-returns-datatype_mismatchunexpected_input_type-error)
- [parse_json](https://docs.databricks.com/aws/en/sql/language-manual/functions/parse_json)
- [explode](https://docs.databricks.com/aws/en/sql/language-manual/functions/explode)
- [型を指定した抽出](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_get)
- [try_variant_get](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_variant_get)
- [公式資料・配列とオブジェクトの展開](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_explode)
- [外側を保持する展開](https://docs.databricks.com/aws/en/sql/language-manual/functions/variant_explode_outer)
- [is_variant_null](https://docs.databricks.com/aws/en/sql/language-manual/functions/is_variant_null)
- [from_json](https://docs.databricks.com/aws/en/sql/language-manual/functions/from_json)

#Databricks #SQL #JSON #VARIANT #データエンジニアリング
