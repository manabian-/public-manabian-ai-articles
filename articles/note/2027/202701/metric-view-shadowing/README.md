# Databricks SQL のメトリックビューで同名列を追加・置換すると、売上合計はどう変わるか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks SQL のメトリックビューで、集計式（メジャー）が参照する列と同じ名前の列を作った場合の検証記事です。

[メトリックビューのクエリ方法](https://docs.databricks.com/aws/en/uc-semantics/metric-views/query)

[Databricks SQL 2026.49 の変更点](https://docs.databricks.com/aws/en/sql/release-notes/2026#2026-49-features)

## この記事の全体像

`SUM(amount)` で売上合計が 600 になるデータで、派生テーブルに `999 AS amount` を追加すると、元の `amount` も残した場合は列名が曖昧というエラーになりました。元の列を外して同名の定数に置き換えると、エラーが出ずに **2997** が返りました。共通テーブル式（CTE）内で先にメジャーを評価すると、同名の定数を並べても 600 でした。

![SUM(amount) で売上合計が 600 になるデータで、派生テーブルに 999 AS amount を追加すると、元の amount も残した場合は列名が曖昧というエラーになりました。元の列を外して同名の定数に置き換えると、エラーが出ずに 2997 が返りました。共通テーブル式（CTE）内で先にメジャーを評価すると、同名の定数を並べても 600 でした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/metric-view-shadowing/images/01-overview.png)

## リリースノートから予想した結果

Databricks SQL 2026.49 のリリースノートには、サブクエリや CTE などに同名の列があっても、メジャーはビュー自身の列を読むとあります。そこで、元の列を残せば 600、必要な列を落とせば `METRIC_VIEW_MEASURE_COLUMN_SHADOWED` と予想しました。

2027年1月2日（日本時間）に、Codex が AWS Databricks の Serverless SQL Warehouse（Current）で検証しました。2026年12月16日に Current への段階配信が始まった版で、次の SQL の結果も `2026.49` でした。

```sql
SELECT current_version().dbsql_version;
```

## 3 件の売上で基準を作る

Unity Catalog の書き込み可能な検証用スキーマを選択します。ウェアハウスの CAN USE、親カタログの USE CATALOG、スキーマの USE SCHEMA と CREATE TABLE が必要です。既存テーブルを使う場合は参照元への SELECT も確認してください。

[メトリックビューの作成と必要な権限](https://docs.databricks.com/aws/en/uc-semantics/metric-views/create)

`mv_sales` が未使用であることを確認し、次の SQL を 1 文ずつ実行します。作成に失敗した場合は以降を実行しません。

```sql
CREATE VIEW mv_sales
WITH METRICS
LANGUAGE YAML AS $$
version: 1.1
source: |
    SELECT * FROM VALUES
        (1, 'East', 100),
        (2, 'East', 200),
        (3, 'West', 300)
    AS sales(sales_id, region, amount)
dimensions:
    - name: sales_id
      expr: sales_id
    - name: region
      expr: region
    - name: amount
      expr: amount
measures:
    - name: total_sales
      expr: SUM(amount)
$$;

SELECT MEASURE(total_sales) FROM mv_sales;

SELECT region, MEASURE(total_sales)
FROM mv_sales
GROUP BY region ORDER BY region;
```

直接集計すると全体は 600、East は 100 + 200 で 300、West は 1 件で 300 でした。

## CTE の外でメジャーを評価できるか

```sql
WITH t AS (
    SELECT region, amount, total_sales, 999 AS amount
    FROM mv_sales
)
SELECT MEASURE(total_sales) FROM t;
```

結果は `METRIC_VIEW_IN_CTE_NOT_SUPPORTED`（42K0E）でした。次節の比較表に示す 5 通りに内側の SELECT 句を変えても、全体・地域別とも同じエラーです。地域別では外側を `SELECT region, MEASURE(total_sales) FROM t GROUP BY region ORDER BY region` に変えました。この形では、同名列が影響したか判定できません。

## FROM 句の中に SELECT を置いて比較する

次は、内側の SELECT の結果を派生テーブルとして使います。外側で初めてメジャーを評価する形は、公式のクエリ例とは異なる検証用の書き方です。

```sql
SELECT MEASURE(total_sales)
FROM (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
) t;

SELECT region, MEASURE(total_sales)
FROM (
    SELECT region, total_sales, 999 AS amount
    FROM mv_sales
) t
GROUP BY region ORDER BY region;
```

内側の SELECT 句だけを次のように変えました。数値は全体、East、West の順です。エラーは全体と地域別の両方で発生しました。

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/metric-view-shadowing/images/02-table.png)

定数の列名を `dummy` から `amount` に変えただけで、2 行目の 600 が 3 行目のエラーに変わりました。最後の行では East が 999 × 2、West が 999 × 1 です。どちらも件数に定数を掛けた値と一致しました。各行の先頭に `sales_id` を加えて再実行しても、結果は同じでした。

## 参照元を明記するとどうなるか

次の文で自分が作った検証用ビューを削除し、冒頭の CREATE VIEW の `expr: SUM(amount)` を `expr: SUM(source.amount)` に変更して再実行します。

```sql
DROP VIEW mv_sales;
```

この定義で、上の 5 通りの派生テーブルを試すと、いずれも全体 600、East と West は各 300 でした。置換の例は再作成してもう一度試し、`SUM(source.amount)` で 600、`SUM(amount)` に戻すと 2997 になることを確認しました。

## CTE 内で集計を済ませる

もう一度 `DROP VIEW mv_sales;` を実行し、冒頭の CREATE VIEW をそのまま実行して `SUM(amount)` の定義に戻します。公式例のように CTE 内で `MEASURE()` を使いました。集計済みの値は通常の列として取り出せます。

```sql
WITH t AS (
    SELECT MEASURE(total_sales) AS sales, 999 AS amount
    FROM mv_sales
)
SELECT * FROM t;

WITH t AS (
    SELECT region, MEASURE(total_sales) AS sales, 999 AS amount
    FROM mv_sales
    GROUP BY region
)
SELECT * FROM t ORDER BY region;
```

全体は `(600, 999)`、地域別は `(East, 300, 999)` と `(West, 300, 999)` でした。ここでの `SELECT *` の対象は集計後の CTE です。公式資料ではメトリックビューを直接クエリするときの `SELECT *` は非対応です。

最後に今回作成したビューを削除します。

```sql
DROP VIEW mv_sales;
```

## 集計値を確認するときの注意点

今回の環境では、予想した `METRIC_VIEW_MEASURE_COLUMN_SHADOWED` は一度も出ませんでした。旧版との比較はしておらず、リリースノートとの違いが生じた原因や内部での変更の適用状況は未確認です。

別の列を加えて売上を利用するなら、CTE 内で集計し、追加列には用途が分かる別名を付けることをおすすめします。既存 SQL を見直す場合は、直接集計した値と地域別の内訳まで照合してください。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/metric-view-shadowing/README.md)

#Databricks #DatabricksSQL #UnityCatalog #SQL #データ分析
