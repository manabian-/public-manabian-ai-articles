# Databricks SQL の try_element_at は添字 0 でも NULL を返すのか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL で配列の要素を取り出す `try_element_at` に、0 や負の添字を渡したときの挙動を検証します。

[Databricks 公式ドキュメント｜try_element_at](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_element_at)

[Databricks 公式ドキュメント｜element_at](https://docs.databricks.com/aws/en/sql/language-manual/functions/element_at)

[Databricks 公式ドキュメント｜get](https://docs.databricks.com/aws/en/sql/language-manual/functions/get)

[Databricks 公式ドキュメント｜nullif](https://docs.databricks.com/aws/en/sql/language-manual/functions/nullif)

## この記事の全体像

`try_element_at` に配列 `[10, 20, 30]` を渡すと、添字 4 は NULL、0 は `INVALID_INDEX_OF_ZERO` になりました。空配列でも 0 はエラーでしたが、配列自体が NULL の場合は 0 でも NULL が返りました。先頭を 1、末尾を -1 と数え、0 を欠損として扱うなら、`NULLIF(idx, 0)` で添字を変換できます。

![try_element_at に配列 ［10, 20, 30］ を渡すと、添字 4 は NULL、0 は INVALID_INDEX_OF_ZERO になりました。空配列でも 0 はエラーでしたが、配列自体が NULL の場合は 0 でも NULL が返りました。先頭を 1、末尾を -1 と数え、0 を欠損として扱うなら、NULLIF(idx, 0) で添字を変換できます。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/try-element-at-zero/images/01-overview.png)

## 先頭を 1 と数えるデータに 0 が混じったら

たとえば、何番目の値を取得するかを示す列に、未指定を表す 0 が入るとします。`element_at` を `try_element_at` に変えるだけで処理を続けられるかを確かめました。

公式仕様では、両関数とも正の添字は 1 から、負の添字は末尾から数えます。`try_element_at` が NULL を返す範囲外の条件は、添字の絶対値が配列の長さを超えることです。0 は別にエラーと定められています。比較に使う `get` の仕様では、添字は 0 から始まり、負の値や範囲外の値を渡すと NULL が返ります。

2027年1月2日（日本時間）、生成AI が AWS の Databricks SQL Warehouse で次の文を個別に実行しました。

```sql
SELECT current_version().dbsql_version;
SET ANSI_MODE;
```

実行結果は 2026.49、[ANSI_MODE](https://docs.databricks.com/aws/en/sql/language-manual/parameters/ansi_mode) は true でした。既存の SQL Warehouse を利用できる権限（[CAN USE](https://docs.databricks.com/aws/en/dev-tools/sql-execution-tutorial)）で、合成データのみを使いました。設定変更やテーブル作成はしていません。

## 添字 0 を 4 通りで比較する

エラーが出てもほかの結果を確認できるよう、次の SQL は 1 文ずつ選択して実行してください。

```sql
SELECT element_at(arr, idx) AS v
FROM VALUES (array(10,20,30), 0) AS t(arr, idx);

SELECT try_element_at(arr, idx) AS v
FROM VALUES (array(10,20,30), 0) AS t(arr, idx);

SELECT get(arr, idx) AS v
FROM VALUES (array(10,20,30), 0) AS t(arr, idx);

SELECT try_element_at(arr, NULLIF(idx, 0)) AS v
FROM VALUES (array(10,20,30), 0) AS t(arr, idx);
```

最初の 2 文はともに `INVALID_INDEX_OF_ZERO`、3 文目は 10、4 文目は NULL でした。`get` は 0 を先頭と解釈します。4 文目では `NULLIF` が 0 を NULL に変換してから `try_element_at` に渡します。

## 添字 1 で取得する値も変わる

各文の `VALUES` 内の第 2 項を次の添字に差し替えました。NULL には `CAST(NULL AS INT)` を使いました。右端は 4 文目の結果です。

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/try-element-at-zero/images/02-table.png)

範囲外エラーは `INVALID_ARRAY_INDEX_IN_ELEMENT_AT`、0 エラーは `INVALID_INDEX_OF_ZERO` です。どちらも SQLSTATE は `22003` でした。

添字 1 を渡すと、`try_element_at` は 10、`get` は 20 を返します。エラーが出なくても、選んだ値は変わります。末尾を表す -1 でも、`get` では 30 を取得できません。

## 空配列と NULL の配列で 0 を試す

`array(10,20,30)` を次の式にそれぞれ置き換え、同じ 8 種類の添字を試しました。通常の配列と合わせて、3 種類の配列 × 8 種類の添字 × 4 通りの式で計 96 文です。

- 空配列には `CAST(array() AS ARRAY<INT>)` を使いました。
- 配列自体が NULL の場合には `CAST(NULL AS ARRAY<INT>)` を使いました。

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/try-element-at-zero/images/03-table.png)

空配列には要素がありませんが、配列そのものは存在します。今回の実測では、配列自体を NULL にすると添字 0 でもエラーは出ませんでした。これは定数を使った SQL の観測結果です。内部の評価順や別の設定、Databricks Runtime での動作は確認していません。

## 入力の 0 が何を表すかで選ぶ

0 が先頭を示すデータには `get(arr, idx)` が合います。1 が先頭、-1 が末尾で、0 が未指定なら `try_element_at(arr, NULLIF(idx, 0))` を使うと、両端の取り出し方を保てます。

ただし、後者の戻り値だけを見ると、未指定の 0 と範囲外の 4 はどちらも NULL です。未指定と入力ミスを分けて集計する場合は、変換前の添字も残しておきます。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/try-element-at-zero/README.md)

#Databricks #DatabricksSQL #SQL #配列 #データエンジニアリング
