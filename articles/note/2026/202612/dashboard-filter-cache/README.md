# Databricks AI/BI ダッシュボードでフィルターを戻すと追加 SQL は0件。10万行と100 MB の境界を試す

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian はダッシュボードでフィルターを操作し、各回の読み込み完了を確認しました。

本記事では、Databricks AI/BI ダッシュボードのフィルター処理と Dashboard Cache の挙動を検証します。

[Databricks 公式｜データセットの最適化とキャッシュ](https://docs.databricks.com/aws/en/dashboards/caching)

## この記事の全体像

Databricks AI/BI ダッシュボードでフィルターを A → C → A と切り替えると、追加の集計 SQL は5件、5件、0件でした。100,000行と100,001行で挙動が分かれた一方、容量は文字列の合計が99.95 MB でも集計 SQL が実行されました。A に戻したとき、どこで結果を再利用したかは実行履歴だけでは特定できません。

![初回の A と C で各5件、A の再選択で0件。8データセットの合計。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/303cf6abf9ad4a831dc579e29831dc47fa897fa9/articles/note/2026/202612/dashboard-filter-cache/images/01-overview.png)

初回に SQL Warehouse で集計した5種類も、2回目の A では追加の集計 SQL がありませんでした。

## 画面では A も C も 33.33K

2026年12月30日、AWS 版 Databricks Free Edition の Serverless Starter Warehouse を使いました。下書きのダッシュボードに8つの件数カウンターを置き、同じタブで共通フィルターを All → A → C → A と切り替えました。途中で Refresh は押していません。

![A に戻した画面の一部。上段の3枚はいずれも 33.33K。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/303cf6abf9ad4a831dc579e29831dc47fa897fa9/articles/note/2026/202612/dashboard-filter-cache/images/02-screen.png)

上段中央の10万行では、A は33,334件、C は33,333件です。画面ではどちらも 33.33K と表示されました。

そこで、各操作の後に Query History を取得し、対象ダッシュボードの実行 ID を比較しました。初期表示の26件は、スキーマ確認8件、データ取得8件、件数集計5件、フィルター候補の取得5件です。

## 10万行から1行増やすと、どこで集計するのか

公式資料によると、10万行以下かつ100 MB 以下なら、初回の読み込み後にブラウザで絞り込みと集計ができます。どちらかを超えると、サーバー側で処理します。

行数の比較には、A、B、C を順番に割り当てた合成データを使いました。次の SQL の行数だけを変え、各カウンターで `COUNT(payload)` を集計しました。

```sql
SELECT chr(65 + int(id % 3)) AS segment,
       randstr(11, 628) AS payload
FROM range(100001)
```

![99,999行、100,000行、90 MBは全操作で0件。100,001行と99.95、100、100.05、110 MBは順に1件、1件、0件。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/303cf6abf9ad4a831dc579e29831dc47fa897fa9/articles/note/2026/202612/dashboard-filter-cache/images/03-results.png)

100,000行までは A、C とも追加 SQL がなく、100,001行では A と C の初回に1件ずつ増えました。

100,001行で初めて A を選んだとき、SQL Warehouse は元の SQL を `WITH q AS (...)` で囲み、`WHERE segment IN ('A')` で絞って件数を求めました。10万行以下の結果はブラウザ処理と整合します。

## 99.95 MB でも集計 SQL が実行された

容量の比較では50,000行に固定し、文字列の長さを変えました。表の MB は `SUM(octet_length(segment) + octet_length(payload))` を100万で割った値です。

90 MB では追加 SQL がなく、99.95 MB では実行されました。Databricks が判定に使ったバイト数は未確認です。文字列の合計だけでは、100 MB 付近で処理場所が切り替わる境界を特定できませんでした。

## 2回目の A は SQL 結果キャッシュにヒットしたのか

Query History の累計は初期表示の26件から、A で31件、C で36件に増えました。**A に戻した後も36件で、実行 ID はすべて同じでした。**

初回の A と C で追加された計10件は、いずれも `result_from_cache` が `false` でした。2回目の A では、SQL Warehouse に新しい実行記録がなく、SQL 結果キャッシュのヒットとしては数えられません。

公式資料には、10万行を超えるデータセットでも、過去24時間に同じフィルターを使っていれば再実行を省けるとあります。今回の結果はこの説明と合います。ただし、同じタブでの操作なので、Dashboard Cache とブラウザ内のどちらで結果を再利用したかは切り分けられません。24時間後の挙動も未検証です。

## 参考資料

[Databricks 公式｜データセットの最適化とキャッシュ](https://docs.databricks.com/aws/en/dashboards/caching)

#Databricks #ダッシュボード #SQL #キャッシュ #データ分析
