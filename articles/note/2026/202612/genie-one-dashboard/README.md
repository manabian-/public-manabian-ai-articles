# Databricks の Genie One で AI/BI ダッシュボードを探す　リンクを押すと会話の横にグラフが開いた

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

この記事では、Databricks の Genie One で既存の AI/BI ダッシュボードを検索し、ブラウザー版で開くまでの動作を検証します。

[Databricks「Genie One MCP サーバー」](https://docs.databricks.com/aws/ja/agents/mcp-tools/genie-mcp)

[Databricks「ダッシュボード」](https://docs.databricks.com/aws/ja/dashboards/)

## この記事の全体像

Databricks の Genie One で、名前を知らない AI/BI ダッシュボードを探し、会話を続けながらグラフを見られるのでしょうか。小売の検証データについて日本語で集計条件を伝えると、Genie One は目的のダッシュボードへのリンクを返しました。ブラウザー版でそのリンクを押すと、チャットを中央に残したまま、右側に既存のダッシュボードが開きました。

![左にナビゲーション、中央に回答のリンク、右に地域別の棒グラフが並ぶ画面](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d7f981456be7595492e76e2e13cc28d0dd9a090a/articles/note/2026/202612/genie-one-dashboard/images/01-overview.png)

図1　リンクを押した後の画面配置を模式図にしました。

## ダッシュボードの名前を知らないときの聞き方

見たいのは、決済が済んだ注文について、売上から返金を引いた金額です。地域ごとの差がわかるグラフを、すでに誰かが作っていないか探します。

「検証用の小売データで、決済済みの売上から返金を引いた金額を地域別に比較したいです。これを見られる既存の AI/BI ダッシュボードを1つ探して、開くための直接リンクを返してください。」

上の質問はプロジェクト名を伏せた抜粋です。実際には、SQL の実行は不要で、既存の資産の参照に限ることも伝えました。ダッシュボード名も指標名も伝えていません。返ってきたリンクの ID を Databricks の Lakeview API で照合すると、検証用に公開したダッシュボードの ID と一致しました。

## 回答のリンクを押すと、画面のどこに開くか

ブラウザー版で「ダッシュボードを表示できるわけではないのね」と尋ねると、Genie One はダッシュボードそのものを表示する機能はないと答え、リンクを案内しました。

リンクを押すと、画面の右側にダッシュボードのタイトルと North、South の棒グラフが現れました。上部には「Edit draft」と「Share」があり、メニューには「Fullscreen」や「Download as PDF」も並んでいました。中央には直前のやり取りと質問の入力欄が残っています。

回答本文にダッシュボードを埋め込むことと、リンクを押して回答の隣にダッシュボードを開くことは、別の動作です。フィルター操作や PDF のダウンロードは試していません。

## Genie One MCP に6通りの質問を送る

ブラウザーでの確認とは別に、Databricks on AWS の1つのワークスペースで、外部のツールから Genie One に質問できる MCP サーバーを使いました。対象は合成データを使った公開済みダッシュボード1件です。

`genie_ask` で質問を送り、`genie_poll_response` で回答が完成するまで繰り返し確認しました。同じユーザーが5つの会話で計6回質問し、各条件は1回ずつ試しました。図2に6通りの質問と結果をまとめました。

![正式名称10.67秒、指標名20.64秒、日本語の集計条件19.57秒、埋め込み依頼10.51秒、数値の追加質問23.25秒、架空の正式名称10.26秒](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d7f981456be7595492e76e2e13cc28d0dd9a090a/articles/note/2026/202612/genie-one-dashboard/images/02-cases.png)

図2　所要時間は質問の送信から最終回答の取得までを測りました。リンクを押してからグラフが開くまでの時間は含みません。

正式名称、指標名、日本語の集計条件のどれで探しても、同じ公開版のリンクが返りました。一方、架空の名前で完全一致を求めると、似た名前の候補には触れつつ、完全に一致するものはないと回答しました。

公開版の URL を渡し、チャットに埋め込んで操作できるように頼みました。Genie One は埋め込みはできないと答え、代わりに求めていたグラフの軸や集計用の SQL をリンクとともに返しました。6件とも MCP の最終応答はテキスト形式でした。この記録だけでは、リンクを押した後の画面配置まではわかりません。

## 続けて金額を聞くと、どの SQL が動いたか

正式名称で探した会話で、続けて「地域別の数値を表にして、最大の地域と合計も答えてください」と頼み、読み取り専用の SELECT を許可しました。このときだけ SQL が2本実行されました。1本目は地域別の集計で、空白をそろえるとダッシュボードに定義した SQL と一致しました。2本目は合計を求める SQL です。

地域別の集計を読みやすく整え、テーブル名を `example_orders` に置き換えました。

```sql
SELECT region, SUM(gross_usd - refund_usd) AS lagoon_yield_usd
FROM example_orders
WHERE status = 'SETTLED'
GROUP BY region
ORDER BY region
```

`genie_get_query_result` で取得した結果は North が140米ドル、South が80米ドルで、合計は220米ドルでした。ダッシュボードの定義 SQL を SQL ウェアハウスで別途実行しても、地域別の金額は一致しました。

![North は140米ドル、South は80米ドル、合計220米ドル](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d7f981456be7595492e76e2e13cc28d0dd9a090a/articles/note/2026/202612/genie-one-dashboard/images/03-values.png)

図3　決済済みの注文だけを集計すると、North が South を60米ドル上回りました。

ここで比較したのは、Genie One が実行した SQL の結果と、定義 SQL を別途実行した結果です。画面のグラフがいつ更新されたかは確認していません。

## 既存のグラフを見たいときはリンクを頼む

今回のようにダッシュボードの名前がわからないときは、対象のデータ、集計条件、比較したい単位を伝え、最後に「既存の AI/BI ダッシュボードを探して、直接リンクを返してください」と添えると、探してほしいものが明確になります。回答にリンクがあれば、ブラウザー版で押してみてください。

## 参考資料

[Databricks「Genie One MCP サーバー」](https://docs.databricks.com/aws/ja/agents/mcp-tools/genie-mcp)

[Databricks「ダッシュボード」](https://docs.databricks.com/aws/ja/dashboards/)

#Databricks #GenieOne #ダッシュボード #MCP #データ分析
