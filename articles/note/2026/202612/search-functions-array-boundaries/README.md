# Databricks の search_word と search_substring は何が違うのか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の `search_word` と `search_substring` の挙動を検証します。

[Databricks 公式ドキュメント｜search_word](https://docs.databricks.com/aws/en/sql/language-manual/functions/search_word)

[Databricks 公式ドキュメント｜search_substring](https://docs.databricks.com/aws/en/sql/language-manual/functions/search_substring)

## この記事の全体像

ログから `error` を探すとき、`search_word` は単語の両端を確認し、`search_substring` は `errors` や `noerror` にも一致しました。では、ログを配列で持ち、`disk` と `error` の両方を探すときはどうでしょうか。どちらの関数でも、2語を1回で指定すると、同じ要素に両方の語が必要でした。

![別要素にある2語は一括検索でFALSE、1語ずつのANDでTRUE。同じ要素にある2語はどちらもTRUE。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f25de39b23ed0f93737309b859a2f4f95af043b6/articles/note/2026/202612/search-functions-array-boundaries/images/01-overview.png)

上の行では、検索を2回に分けて AND で結ぶと、別の要素にある語も拾います。

## 同じログ行に2語が必要な場合

1つの配列に複数のログ行が入っているとします。ID 1 では、ディスクに言及した行とエラーを記録した行が別です。これを「同じ行で両方に言及した」と数えてよいかが、条件の書き分けどころです。

検証は生成AIが行いました。2026年12月31日（日本時間）、AWS の Databricks Serverless Notebook Job で合成データを使って実行しました。Spark は 4.2.0、`current_version().dbr_version` は `19.19.x-aarch64-photon-scala2.13` でした。公式の適用先は Databricks SQL と Databricks Runtime 19 です。今回は既存の Job 実行権限を使い、テーブルの作成や管理設定の変更は行っていません。

```sql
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
```

W は `search_word`、S は `search_substring` です。「一括」は2語を同時に指定し、「分割」は1語ずつの結果を AND で結びました。以下の表では T が TRUE、F が FALSE、N が NULL です。

| ID | W 一括 | S 一括 | W 分割 | S 分割 |
| --- | --- | --- | --- | --- |
| 1 | F | F | T | T |
| 2 | T | T | T | T |
| 3 | F | T | F | T |

ID 1 では、分割した2つの条件を別々の要素が満たしました。ID 3 では `disk errors` の中で `error` の直後に s が続くため、単語としては一致しません。3行とも期待どおりでした。

両関数の公式仕様では検索対象の文字列に `UTF8_BINARY` が必要です。複数の検索語は順序や間隔を問わず、1つの検索対象文字列にすべて含まれる必要があります。単語境界は Unicode UAX #29 に基づく ICU の単語分割で判定されます。今回の単語の実測は英字の例に限ります。

配列に NULL が含まれ、一致する要素がない場合は、今回のように検索語がすべて非 NULL なら、公式仕様上の戻り値は NULL です。NOT を付けても NULL のため、WHERE ではその行が残りません。配列内の NULL は今回の実測範囲外です。

## error を探して6行を比較する

既定では W が2件、S が4件でした。大文字と小文字を区別しない `case => 'insensitive'` を指定した Wi と Si では、それぞれ ID 3 の `ERROR` が加わり、3件と5件になりました。

```sql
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
```

全行で `collation(msg)` が `SYSTEM.BUILTIN.UTF8_BINARY` でした。NULL と FALSE の違いを残すため、判定を SELECT に並べています。

| ID | 入力 | W | S | Wi | Si |
| --- | --- | --- | --- | --- | --- |
| 1 | error | T | T | T | T |
| 2 | errors | F | T | F | T |
| 3 | ERROR | F | F | T | T |
| 4 | disk error detected | T | T | T | T |
| 5 | noerror | F | T | F | T |
| 6 | NULL | N | N | N | N |

空の検索語も試しました。表の「空」は `search_substring(msg, '')` の結果です。

| ID | LIKE | ILIKE | contains | 空 |
| --- | --- | --- | --- | --- |
| 1 | T | T | T | T |
| 2 | T | T | T | T |
| 3 | F | T | F | T |
| 4 | T | T | T | T |
| 5 | T | T | T | T |
| 6 | N | N | N | N |

6行すべてで期待値と一致しました。この入力では LIKE と contains が S と、ILIKE が Si と同じ結果でした。LIKE のパターンに使える `%` や `_` を検索語自体に含めた場合の同等性までは確認していません。

`search_substring` の空の検索語は今回の非 NULL の5行すべてに一致しました。検索欄が空のときに全件を表示したくなければ、クエリを組み立てる前に空文字を扱うルールを決めておきます。

## 記号だけの検索と6語目で起きるエラー

公式仕様では、両関数とも1回に指定できる検索語は1〜5個の STRING 定数式です。さらに `search_word` の各非 NULL 検索語には、単独で分割したときに少なくとも1つの単語トークンが必要です。

次の4文は1文ずつ実行しました。後ろの3文はエラーを確認するための例です。

```sql
SELECT
    search_word('a b c d e', 'a', 'b', 'c', 'd', 'e') AS w,
    search_substring('a b c d e', 'a', 'b', 'c', 'd', 'e') AS s;

SELECT search_word('error', '!!!') AS result;

SELECT search_word('a b c d e f', 'a', 'b', 'c', 'd', 'e', 'f') AS result;

SELECT search_substring('a b c d e f', 'a', 'b', 'c', 'd', 'e', 'f') AS result;
```

5語では両方とも TRUE、`'!!!'` は `SEARCH_INVALID_WORD_PATTERN`（SQLSTATE 22023）、6語では両方とも `SEARCH_TOO_MANY_NEEDLES`（SQLSTATE 54023）で、期待した判定とエラークラスに一致しました。

上限を超えたとき、配列に対する検索を複数回に分けると、別々のログ行が条件を満たしてしまう可能性があります。1行に全語が必要なら、配列の要素ごとに条件を適用する設計を検討します。6語を同じ要素で検索する代替実装は今回未検証です。

## 検索結果と高速化の適用範囲

AWS 版リリースノートの2026年12月17日付の一般提供開始は、Unity Catalog 管理テーブルの検索を高速化する Search optimization に関する発表です。両関数それぞれの一般提供日は未確認です。今回は VALUES で判定結果を確認しました。インデックスの構築や速度測定は行っていません。

## 参考資料

[search_word 関数（2026年12月23日更新）](https://docs.databricks.com/aws/en/sql/language-manual/functions/search_word)

[search_substring 関数（2026年12月23日更新）](https://docs.databricks.com/aws/en/sql/language-manual/functions/search_substring)

[Databricks on AWS 2026年12月リリースノート（12月29日更新）](https://docs.databricks.com/aws/en/release-notes/product/2026/december)

[Accelerating Full-Text Search in the Lakehouse with Search Optimization（2026年12月17日公開）](https://www.databricks.com/blog/accelerating-full-text-search-lakehouse-search-optimization)

#Databricks #SQL #ログ分析 #全文検索 #データエンジニアリング
