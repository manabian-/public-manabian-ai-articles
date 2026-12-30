# Databricks Metric View で4行と100万行を分けた WHERE 条件。物理化先の自動切り替えを検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian は Query Profile を2件取得し、検証用に提供しました。

本記事では、Databricks の Unity Catalog Metric View で、集計の粒度やフィルター条件によって物理化データの参照先がどう変わるかを検証します。

[Databricks 公式｜Materialization for metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/materialization)

[Databricks 公式｜Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile)

## この記事の全体像

Databricks の Unity Catalog Metric View で、カテゴリ別売上を求める SQL に商品 ID の条件を加えると、どのデータを読むのでしょうか。集計と明細の両方を物理化したところ、条件なしではカテゴリ別の集計4行を使い、商品 ID で絞ると結合済みの明細を使いました。基表を直接参照した SQL では、今回の7条件で物理化先への自動書き換えは確認できませんでした。

![同じ Metric View で絞り込みなしなら by_category を4行、商品 ID が2なら joined_rows を100万行スキャン。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aa5f72d99a5a68addd04378486b92313443a19a6/articles/note/2026/202612/metric-view-query-rewrite/images/01-overview.png)

GROUP BY は同じでも、WHERE の条件で参照先が変わりました。

## 商品 ID を指定すると、なぜ明細が必要になる？

カテゴリ C の売上は 750,000 です。そのうち商品 ID が 2 の売上は 501,000 でした。カテゴリ別の合計だけを保存すると、この内訳を取り出せません。

実際に使った SQL です。ビュー名は短くしています。WHERE の1行を外した場合と比較しました。

```sql
SELECT category, MEASURE(revenue) AS total
FROM rw_both
WHERE product_id = 2
GROUP BY category;
```

Databricks Free Edition のサーバーレス SQL Warehouse で、売上100万行と商品1,000行を商品 ID で結合しました。売上合計を revenue、件数を n_sales と定義しています。

次は Metric View の YAML から物理化の設定を抜き出したものです。**aggregated** でカテゴリ別の売上合計を、**unaggregated** で結合済みの明細を保存します。

```yaml
materialization:
  mode: relaxed
  materialized_views:
    - name: by_category
      type: aggregated
      dimensions: [category]
      measures: [revenue]
    - name: joined_rows
      type: unaggregated
```

## 7条件で集計、明細、基表のどれを読んだか

物理化の設定を「集計のみ」「明細のみ」「両方」「なし」に変えた4つの Metric View と、基表を直接 JOIN する SQL を比較しました。7条件ごとに5方式の結果が一致し、計35通りの参照先を `EXPLAIN EXTENDED` の Physical Plan で確認しました。

![集計のみの場合はカテゴリ別売上、総額、カテゴリ C の売上で集計を使い、残る4条件で基表を参照。明細のみの場合は全条件で明細を使用。両方ある場合は最初の3条件で集計、残る4条件で明細を使用。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aa5f72d99a5a68addd04378486b92313443a19a6/articles/note/2026/202612/metric-view-query-rewrite/images/02-routing.png)

売上総額は、カテゴリ別の4行を足し直して求められました。

カテゴリ別でも、売上を件数に変えると参照先が変わりました。集計済みの4行に保存したメジャーは売上合計だけで、件数は含みません。明細も物理化していれば明細を読み、集計しかなければ基表に戻りました。

## Query Profile で集計処理の有無を確認

代表2件の実行グラフを確認しました。どちらも `METRIC_VIEW_MATERIALIZATION_MATCH` が記録され、実際の参照先が実行計画と一致しました。

![集計だけを物理化したビューの条件なしの実行では4行を読み集計処理なし。両方を物理化したビューで商品 ID を2に絞ると100万行をスキャンし、1,000行を読み1行に集計。両方とも JOIN なし。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aa5f72d99a5a68addd04378486b92313443a19a6/articles/note/2026/202612/metric-view-query-rewrite/images/03-profile.png)

結合済み明細を使ったクエリには Grouping Aggregate が残りました。

商品 ID が 2 の実行では、履歴のスキャン行数は100万行、Query Profile の Rows read は1,000行です。条件に合う1,000行から、カテゴリ C の売上1行を返しました。

## 基表を直接 JOIN した SQL も書き換わる？

基表を直接 JOIN してカテゴリ別に SUM を計算すると、売上と商品の計1,001,000行を読みました。物理化なしの別の Metric View でも、読み込みは計1,001,000行でした。初回は両方とも SQL 結果キャッシュがヒットしたので、ORDER BY を加え、キャッシュがヒットしない実行で読み込み行数を確認しました。

以前の検証で AI/BI ダッシュボード用に物理化したデータも調べました。今回の Metric View を物理化する前に、ダッシュボードと同じ SQL の実行計画を確認すると、参照先は基表でした。内部ビューの直接指定は `USE SCHEMA` 権限がなく、実行計画を取得できませんでした。

物理化する集計を決めるときは、**GROUP BY に並ぶ列、WHERE で絞る列、必要なメジャー**をセットで確認します。商品別の絞り込みが多いなら、商品 ID を含めた集計も比較候補です。

## 参考資料

[Databricks 公式｜Materialization for metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/materialization)

[Databricks 公式｜Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile)

[Databricks 公式｜Dataset materialization in AI/BI dashboards](https://docs.databricks.com/aws/en/dashboards/materialization)

#Databricks #UnityCatalog #MetricView #SQL #クエリ最適化
