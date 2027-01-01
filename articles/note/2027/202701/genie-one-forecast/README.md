# Databricks Genie One は事前の指示なしで Metric View から売上を予測できるか？

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks Genie One に Metric View の売上予測を依頼し、事前のインストラクションの有無と、予測関数 `ai_forecast` がどこで実行されたかを検証します。

[Databricks 公式ドキュメント｜Genie One のチャット](https://docs.databricks.com/aws/en/genie-one/chat)

[Databricks 公式ドキュメント｜ワークスペース共通の指示](https://docs.databricks.com/aws/en/genie-one/workspace-instructions)

[Databricks 公式ドキュメント｜Metric View](https://docs.databricks.com/aws/en/metric-views)

[Databricks 公式ドキュメント｜ai_forecast 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_forecast)

## この記事の全体像

Genie One は、事前に指示を登録しなくても Metric View から売上を予測できるのでしょうか。今回の MCP 経由の検証では、ビュー名と期間、90%の予測区間を質問に書くと、最初の3会話のうち2件で11日分が基準 SQL の結果と一致しました。残る1件は検証側で6分後に打ち切ったため、最終的な成否は未確定です。特定の Agent に予測を任せる場合は、回答の表だけでは、どこで関数が実行されたかを判断できません。

![指示の事前登録なしでの予測、Agent 指定時の関数実行、予測区間の確認](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/3a270c35ce6881b6cc70d1d8d7764db4c06dfd4c/articles/note/2027/202701/genie-one-forecast/images/01-overview.png)

Agent 側で関数の実行を確認できなかった条件でも、Genie One 側で予測に成功した会話がありました。

## 関数名を書かずに売上を予測してもらう

最初の質問では、どの売上を何日分予測するかと、必要な予測区間を伝えました。ビュー名は例示用に置き換えています。

「demo_forecast.scenario.daily_sales の日別売上の時系列から、2026年3月26日から4月5日までの11日分の売上を予測し、90%の予測区間とともに日別に表示してください。」

2027年1月1日（日本時間）に Databricks on AWS の Genie One MCP サーバーを通じて、毎回新しい会話で質問しました。ブラウザのチャット画面での動作は未検証です。開始時に利用者から見える Agent は0件で、ワークスペース共通の指示ファイルもありませんでした。過去の利用履歴や自動学習の影響は未確認です。

検証用カタログには、日付と売上合計を定義した Metric View が1つあります。入力は1月1日から3月25日までの84日分で、上昇傾向と曜日ごとの変動を持たせた合成データです。

比較の基準は、Serverless SQL Warehouse（2X-Small、Current）で直接実行した次の SQL です。`MEASURE(sales)` で日別売上を集計します。4月5日までを含めるため、`horizon` に翌日の4月6日を指定しました。

```sql
WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_forecast.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;
```

初日の点予測は183.79、90%予測区間は183.60〜184.04でした。ここでは小数第2位まで表示しています。判定では、11日分の日付、点予測、下限、上限を丸めずに照合しました。**一致が示すのは基準 SQL と同じ結果が得られたことです。** 将来の売上に対する予測精度は評価していません。

## 質問に関数名を加えると初回から一致するか

`ai_forecast version 1 を使ってください。` と追記した3件では、初回の予測 SQL で一致したものは0件でした。同じ会話内での再試行を含めた最終結果は3件とも一致しました。

![事前登録なしで質問を変えたときの初回と最終の予測 SQL、回答表の一致件数](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/3a270c35ce6881b6cc70d1d8d7764db4c06dfd4c/articles/note/2027/202701/genie-one-forecast/images/02-table.png)

表の分子は基準と一致した会話数、分母は条件ごとの会話数です。「初回」は探索用 SQL を除いた最初の予測 SQL、「最終」は完了した会話の最後の予測 SQL です。実行エラーや検証側で打ち切った会話も分母に含めました。6分の上限は処理が長引いたため試行開始後に設けました。同じ質問での追加試行は別の行に示しています。

たとえば、関数名と版を指定した会話の1つでは、予測 SQL が2回失敗しました。初めて実行に成功した3本目は、終了境界が4月5日で、4月4日までの10行が返りました。4本目では終了境界を4月6日に変更し、対象期間で絞り込むと、4月5日までの11行がそろいました。

検証全体の29会話のうち、Genie One の MCP で最終予測 SQL と基準の一致を確認できた20件は、v1 明記が11件、版省略が9件でした。版指定によって一致率が上がるかは未確認です。

残り9件のうち、6件は MCP 側で予測 SQL を確認できませんでした。ほかの3件は検証側の打ち切り、取得した予測 SQL の全件失敗、予測区間の相違が各1件です。Agent 側だけで関数の実行を確認した会話もあるため、20件を29件で割っても予測の成功率は求められません。

### 今回の基準に使った v1 と公式推奨の v2

2027年1月1日に確認した AWS 版の公式資料では、既定の v1 は Public Preview です。今後は v2 が既定となり、v1 は非推奨になる予定です。Databricks は多くの用途で v2 を推奨しています。今回の基準 SQL では、比較する版を固定するために v1 を明記しました。

関数名を伝えなかった最初の3会話のうち2件では、Genie One が最初に生成した予測 SQL に v2 が明記され、依存ファイルを開く際に権限エラーが発生しました。直接 SQL で v2 を指定しても同じエラーが発生し、根本原因は未確認です。

## 指定した Agent が予測したかを確かめる

Agent に指示と SQL 例を登録しても、Genie One がその Agent を使ったかは別に確認する必要があります。Agent 名だけを書いた1件では、回答に11日分の予測がありましたが、対象 Agent の会話数は0件でした。

次に、質問に Agent 名と ID を添えました。同じ Agent に指示と SQL 例を登録した状態で3回、両方を外した状態で3回試しました。どちらの条件でも、回答に対象 Agent へのリンクがあり、Agent 側に3会話ずつ追加されました。

![Agent ID 指定時の関数実行と回答表の一致件数](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/3a270c35ce6881b6cc70d1d8d7764db4c06dfd4c/articles/note/2027/202701/genie-one-forecast/images/03-table.png)

指示と SQL 例を外した条件で、Agent 側の SQL 12本に `ai_forecast` はありませんでした。うち4本は SQL 本文のみ取得でき、実行結果は未取得です。回答表が一致した1件では、Genie One 側で別途 `ai_forecast` が成功していました。

Agent 側の会話は条件ごとの増分で集計しました。個々の質問との対応は未確認です。指示と SQL 例は同時に変更しました。両方を登録した条件の1件では、Agent に渡った質問にも関数名と集計方法が含まれていました。設定変更前の履歴や反映の遅れも考えられるため、それぞれの要因が関数の選択に与えた影響は切り分けられません。

## 回答に「90%」と書かれていても上下限を確認する

Agent を登録せず、ワークスペース共通の指示を設定した3件のうち、1件で点予測だけが基準と一致しました。回答には「90%」とありましたが、実行した SQL では `prediction_interval_width` が省略されていました。

![3月26日の点予測と予測区間の比較。90%指定の下限は183.60、幅省略と95%指定は183.59](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/3a270c35ce6881b6cc70d1d8d7764db4c06dfd4c/articles/note/2027/202701/genie-one-forecast/images/04-table.png)

初日の下限の差は小数第2位で分かります。11日分を丸めずに比較すると、幅を省略した結果は95%を指定した結果と全行一致しました。公式ドキュメントでも、この引数の既定値は `0.95` です。

回答表と説明文の照合も必要です。ある会話では日別表が基準と一致していた一方、回答文の平均は約191.63でした。表から計算した11日間の平均は190.72です。

## 単発の質問と定型業務で確認すること

単発の分析なら、まずビュー名、予測期間、予測区間を質問に書いて試せます。今回は候補のビューが1つでした。複数の売上指標から適切なものを選べるかは未確認です。

**単発の分析でも、回答を採用する前に実行 SQL と結果を確認してください。** 対象のビューと日別集計、予測関数の実行成否、終了境界、予測区間の幅を確認し、点予測と上下限を回答表と照合します。

たとえば、ビュー名を省いてカタログ名だけを指定した3会話のうち2件では、11行の回答表が返ったものの、予測 SQL の成功を確認できませんでした。1件は取得した予測 SQL がすべて失敗し、もう1件で確認できたのは実績を取得する SQL だけでした。

特定の Agent に予測を任せたい場合は、指示と SQL 例を登録し、質問に Agent 名と ID を添えます。そのうえで、Agent 側の実行履歴で関数と引数を確認します。今回、名前と ID を添えた6件すべてで対象 Agent へのリンクがありましたが、質問文の ID で実行先を固定できるという保証は公式資料で確認できませんでした。

毎回同じ計算が必要な定型業務では、検証済みの SQL を直接実行し、平均や最大値もその結果から算出する方法を勧めます。

## 参考資料

[Databricks｜Genie One MCP server](https://docs.databricks.com/aws/en/agents/mcp-tools/genie-mcp)

[Databricks｜Chat in Genie One](https://docs.databricks.com/aws/en/genie-one/chat)

[Databricks｜Add workspace instructions for Genie One chat](https://docs.databricks.com/aws/en/genie-one/workspace-instructions)

[Databricks｜Unity Catalog metric views](https://docs.databricks.com/aws/en/metric-views)

[Databricks｜ai_forecast function](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_forecast)

#Databricks #GenieOne #MetricView #SQL #時系列予測
