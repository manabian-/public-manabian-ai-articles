# Databricks AI/BI で合計は350、内訳は古いまま。Metric View と直接 JOIN で更新を比べる

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian はダッシュボードを操作し、表示値を確認しました。

本記事では、Databricks の AI/BI ダッシュボードで、Unity Catalog Metric View を使う場合と直接 JOIN する場合のキャッシュの挙動を検証します。

[Databricks 公式｜Dataset optimization and caching](https://docs.databricks.com/aws/en/dashboards/caching)

[Databricks 公式｜Unity Catalog metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views)

## この記事の全体像

Databricks の AI/BI ダッシュボードで、商品カテゴリの変更はいつ売上の内訳に反映されるのでしょうか。Metric View を使った SQL と直接 JOIN する SQL のどちらも、Ctrl+R では変更前の内訳が残り、Refresh で更新されました。合計はどちらも350のままでした。

![カテゴリ変更後、Ctrl+R では A 290、B 60。Refresh では A 40、B 310。合計はともに350。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b33182853d784fc8d936c0df40cf1e0eb906f885/articles/note/2026/202612/metric-view-dashboard-cache/images/01-overview.png)

商品1の売上250が、画面上で A から B に移ったのは Refresh 後です。

## 同じ売上を2通りの SQL で集計する

Databricks Free Edition の下書きダッシュボードに、2つの SQL データセットを上下に並べました。どちらも売上（ファクト）と商品（ディメンション）を商品 ID で結び、カテゴリ A、B、合計を表示します。

上段は Metric View で定義した売上合計を MEASURE で取得し、下段は元テーブルを直接 JOIN して集計します。以下はテーブル名を簡略化した集計部分です。

```sql
-- 上段
SELECT category, MEASURE(revenue) AS total
FROM sales_mv
GROUP BY category;

-- 下段
SELECT p.category, SUM(f.amount) AS total
FROM fact f
LEFT JOIN dim p ON f.product_id = p.product_id
GROUP BY p.category;
```

## 売上金額と商品カテゴリを順に変更

まず、商品1の売上を100から250に増やしました。次に、金額を変えずに商品1のカテゴリを A から B に移しました。

変更のたびに両方の SQL を直接実行し、最新の集計値を確認しました。続いて、ブラウザで再読み込み（Ctrl+R）した後と、ダッシュボードで Refresh を押した後の表示を比べました。

![A・B・合計は初期と金額変更後の再読み込みで140・60・200。Refresh で290・60・350。分類変更後の再読み込みでも同じで、Refresh で40・310・350。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b33182853d784fc8d936c0df40cf1e0eb906f885/articles/note/2026/202612/metric-view-dashboard-cache/images/02-results.png)

各変更直後に SQL で確認した値と、Refresh 後の表示値は一致しました。

## 実行履歴でわかること

Query History では、2回の Ctrl+R のいずれでも、ダッシュボードからの追加 SQL は0件でした。Refresh のたびに集計 SQL が各方式で1件ずつ動き、どちらも `result_from_cache = false` でした。集計 SQL の件数からは列の構成を調べる `DESCRIBE QUERY` を除いています。

公式資料によると、元データを変更しても、それだけでは Dashboard Cache は更新されません。今回の表示はキャッシュの再利用と整合しますが、実行履歴だけではどこで結果を再利用したかまでは特定できません。

商品マスタの変更を確かめるなら、**移動元と移動先の売上**を照合します。合計350だけを見ていると、変更前の画面でも正しく見えます。

## 参考資料

[Databricks 公式｜Dataset optimization and caching](https://docs.databricks.com/aws/en/dashboards/caching)

[Databricks 公式｜Unity Catalog metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views)

#Databricks #UnityCatalog #ダッシュボード #SQL #キャッシュ
