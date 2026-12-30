# Databricks AI/BI で Refresh しても売上は 250K。100万行を物理化して JOIN と更新時刻を調べた

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian はダッシュボードを操作し、表示値と Query Profile を確認しました。

本記事では、Databricks の AI/BI ダッシュボードで Dataset Materialization（データセットの物理化）を検証します。

[Databricks 公式｜Dataset materialization in AI/BI dashboards](https://docs.databricks.com/aws/en/dashboards/materialization)

[Databricks 公式｜Local metric views](https://docs.databricks.com/aws/en/dashboards/manage/data-modeling/local-metric-views)

## この記事の全体像

Databricks の AI/BI ダッシュボードで、100万行のデータセットを物理化すると、フィルター変更時に何が省けるのでしょうか。今回の検証では、物理化済みのデータを読むことで元テーブルの JOIN を省けましたが、停止中の SQL Warehouse は起動しました。売上を 250K から 750K に変更しても、画面の Refresh では 250K のままで、スケジュール更新後に 750K が表示されました。

![公開時に結合済みの100万行を保存。カテゴリ B の選択で Warehouse が起動し、SQL が4件実行された。カテゴリ C の売上は Refresh 後に250K、定期更新後に750K。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d554ab210e562e888b074e4b8c2a7d99bd4d5230/articles/note/2026/202612/dashboard-materialization/images/01-overview.png)

カテゴリ C の売上が 750K になったのは、結合済みの明細を更新した後です。

## SQL と Local Metric View は何を保存するか

Databricks Free Edition で、売上100万行と商品1,000行を商品 ID で結びました。カテゴリは A〜D の4つで、各25万行です。

同じダッシュボードを2つ用意し、どちらも公開時に Share data permissions を選びました。片方だけ **Materialize datasets** をオンにし、次の2つを物理化しました。

**画面上段の SQL データセット** は、LEFT JOIN で取得した売上 ID、金額、カテゴリの全行を保存します。

**画面下段の Local Metric View** は、ダッシュボード内で定義した結合済みの明細を保存します。売上合計のメジャーは、フィルターで絞った明細からクエリ実行時に計算します。

## カテゴリ A を選ぶと、実行計画から JOIN が消えた

フィルターを All から A に切り替え、Query Profile で上段の売上集計を比較しました。OFF では元テーブルの Scan と Inner Join があり、ON では物理化先の `baseline` を読み、集計していました。

下段の ON でも、`MEASURE(revenue)` の実行計画に `baseline` の Scan と Aggregate がありました。OFF の集計部分は取得したグラフに含まれなかったため、同じ定義を Unity Catalog に再現し、EXPLAIN で両テーブルの Scan と Join を確認しました。

![All から A に変更。OFF と ON の順に SQL は3件と4件、読取行数は2,928,522と1,000,000、スキャン行数は3,003,000と4,000,000、ファイル数は48と4、バイト数は161,259と2,065,620。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d554ab210e562e888b074e4b8c2a7d99bd4d5230/articles/note/2026/202612/dashboard-materialization/images/02-filter.png)

ON では読んだファイルが減る一方、スキャン行数と読み込みバイト数は増えました。

SQL が1件増えたのは、上段の件数と売上を OFF ではまとめて、ON では別々に集計したためです。クエリの分け方も異なるので、この1回の比較で速度やコストの優劣は決められません。

## 未選択の B で Warehouse が起動

SQL Warehouse の自動停止を待ち、ON 側で A から初めて B に切り替えました。19時53分01秒に集計 SQL が4件届き、02秒に STARTING、04秒に RUNNING を観測しました。停止状態からの検証は ON 側だけです。

## 元データは 750K。なぜ Refresh 後も 250K？

カテゴリ C の売上明細のうち1行の金額を、1から500,001に変更しました。件数は25万件のまま、合計は25万（250K）から75万（750K）に増えます。直接 SQL で合計を確かめてから、両画面で初めて C を選びました。

![C の売上は更新後の直接 SQL と物理化 OFF で750K。ON では250Kで、手動 Refresh 後も同じ。20時の再物理化後に750Kを確認。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d554ab210e562e888b074e4b8c2a7d99bd4d5230/articles/note/2026/202612/dashboard-materialization/images/03-sales.png)

カテゴリ C では、同じダッシュボードの上下で売上が一致しました。

19時57分の Refresh で、集計4件とフィルター候補の取得2件が動きました。全件が SQL 結果キャッシュを使わずに、変更前の明細を保存したビューを読みました。物理化データを更新する `REFRESH MATERIALIZED VIEW` の実行は0件でした。

検証用に追加した20時のスケジュールで、サーバーレスの Lakeflow パイプラインが2本動き、それぞれ100万行を書き込みました。20時01分に画面を確認すると、手動で Refresh を押す前に上下とも 750K でした。表示用 SQL が再実行されたきっかけは特定できていません。

売上が古いときは、公開画面の **︙ → Info → Materialized datasets** で最終物理化時刻と次回の更新予定を確認できます。元データを変更した時刻と照らすと、どの時点の売上を集計しているか判断できます。

## 参考資料

[Databricks 公式｜Dataset materialization in AI/BI dashboards](https://docs.databricks.com/aws/en/dashboards/materialization)

[Databricks 公式｜Local metric views](https://docs.databricks.com/aws/en/dashboards/manage/data-modeling/local-metric-views)

[Databricks 公式｜Query profile](https://docs.databricks.com/aws/en/sql/user/queries/query-profile)

#Databricks #ダッシュボード #SQL #MetricView #データエンジニアリング
