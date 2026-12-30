# [文章改善版]Databricks AI/BI Dashboard で SQL は 250、画面は 100。再読み込みと Refresh の違いを試す

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian はブラウザでダッシュボードを操作し、表示値を確認しました。

## この記事の全体像

Delta テーブルを更新すると、SQL の合計は 100 から 250 に変わりました。公開ダッシュボードは Ctrl+R で再読み込みしても 100 のままで、**ダッシュボード内の Refresh を押すと 250 に変わりました。**

![Delta テーブルの更新後、SQL は 250、ブラウザの再読み込みでは 100、Refresh 後は 250。別のテーブルでは予定時刻後に 350 を確認。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/031dd38c6189aca6b3e085bdc6ee93d9e4354f12/articles/note/2026/202612/dashboard-cache-revised/images/01-overview.png)

別のテーブルを使ったスケジュール更新の検証では、予定時刻の後に合計 350 を確認しました。

## なぜ Ctrl+R では 100 のままだったのか

Databricks はまず Dashboard Cache を調べ、使える結果がなければ SQL の結果キャッシュを調べます。

テーブルの更新で SQL の結果キャッシュは無効になりますが、Dashboard Cache には古い結果が残ることがあります。今回も、Ctrl+R で再表示された 100 は Dashboard Cache の値と考えられます。

## SQL は変更後の初回に再集計し、2回目に結果を再利用

2026年12月30日、AWS 上の Databricks Free Edition で Serverless Starter Warehouse を使いました。手動更新用とスケジュール更新用に、それぞれ Delta テーブルとダッシュボードを用意しました。どちらも共有データ権限で公開し、フィルターやパラメーターは使っていません。

ダッシュボードと照合用の SQL は共通です。テーブル名だけ説明用に置き換えています。

```sql
SELECT count(*) AS row_count,
       sum(amount) AS total
FROM cache_demo;
```

手動更新用のテーブルには `id` が 1 の行だけを入れました。UPDATE で `amount` を 100 から 250 に変えると、SQL は1件、合計 250 を返しました。

スケジュール用のテーブルでは、次の4段階で同じ SELECT を2回ずつ実行し、SQL Statement Execution API の結果と Query History の `metrics.result_from_cache` を照合しました。

![作成、更新、追加、再更新で合計は 100、250、300、350。各段階で SQL の初回はキャッシュミス、2回目はヒット。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/031dd38c6189aca6b3e085bdc6ee93d9e4354f12/articles/note/2026/202612/dashboard-cache-revised/images/02-sql.png)

手動更新分を含む全6組で、2回目の `cache_query_id` は直前の SELECT の実行 ID と一致しました。

この履歴で分かるのは SQL が再利用した結果です。画面の表示値はブラウザで確認しました。

## 合計を 300 から 350 に変えた理由

スケジュール用のテーブルに `amount` が 50 の行を INSERT すると、SQL は2件、合計 300 になりました。予定時刻前に画面を開き直すと、表示は 250 のままでした。

更新予定は12時19分でしたが、その前にも SELECT が走っていました。**300 が表示されても、どちらの実行結果か分かりません。** そこで合計をもう一度変えました。時刻は日本時間です。

**12時18分08秒**　予定時刻前に別の SELECT が実行されました。この時点の合計は 300 です。

**12時18分37秒**　追加した行の `amount` を 50 から 100 に変え、合計を 350 にしました。

**12時19分08秒**　Schedules の指定時刻から8秒後に SELECT が始まり、12時19分09秒に完了しました。購読者は設定していません。

Refresh を押さずにブラウザで再読み込みすると、**2件、合計 350** が表示されました。

確認時点で、その後の SELECT は履歴にありません。スケジュール更新の結果と考えられますが、履歴にあるのはダッシュボード ID で、スケジュール ID とは照合できませんでした。

開いたままのタブで表示が変わるかは未確認です。個別データ権限で試した際は、予定時刻に対応する SELECT を特定できませんでした。

## 「最大24時間」はいつから数える？

公式仕様の「最大24時間」は、ダッシュボードが結果を取得した時刻から数えます。午前9時に取得し、午後3時にテーブルを更新した場合、古い結果が残り得るのは翌朝9時までの最長18時間です。

途中で結果を取り直すこともあります。今回の観察は数分間で、24時間後の挙動は未確認です。SQL のローカルとリモートの結果キャッシュも有効期間は24時間ですが、テーブルの変更で無効になります。

## 朝の会議で使うなら

直前に Refresh を押し、SQL の集計値と照合します。毎朝使う場合は、取り込み完了後に更新するよう Schedules を設定します。

取り込みが遅れると、更新に成功しても前日分までしか集計されないことがあります。合計の横に元データの最終取り込み日時を表示しておくと、遅れに気づけます。

## 参考資料

[Databricks 公式ドキュメント｜ダッシュボードのキャッシュとデータの鮮度](https://docs.databricks.com/aws/en/dashboards/caching)

[Databricks 公式ドキュメント｜Databricks SQL のクエリキャッシュ](https://docs.databricks.com/aws/en/sql/user/queries/query-caching)

[Databricks 公式ドキュメント｜ダッシュボードのスケジュール更新と購読](https://docs.databricks.com/aws/en/dashboards/share/schedule-subscribe)

#Databricks #ダッシュボード #DeltaLake #SQL #キャッシュ
