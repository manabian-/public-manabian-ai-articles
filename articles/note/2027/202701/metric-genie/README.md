# Metric View × Genie Agents × Predictive AI Functions で売上予測を検証。11日分の添付表と回答文は一致するか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Genie Agents が Metric View を参照し、Predictive AI Functions を呼び出す SQL を生成・実行したときの挙動を検証します。

[Unity Catalog の Metric View](https://docs.databricks.com/aws/en/uc-semantics/metric-views)

[Genie Agents API](https://docs.databricks.com/aws/en/genie-agents/conversation-api)

[Databricks 公式ブログ「Predictive AI Functionsで、強力なインサイトと予測を活用」](https://www.databricks.com/jp/blog/unlock-powerful-insights-and-forecasts-predictive-ai-functions)

## この記事の全体像

Metric View で定義した売上を使って、Genie Agents に「4月5日までの売上を予測して」と頼めるでしょうか。今回の検証では、日別に集計する SQL 例と予測期間の指示を両方登録すると、3回とも直接 SQL を実行した結果と同じ11日分の添付表が返りました。ただし、回答の一つで添付表と回答文の最小値が食い違ったため、要約に使う数値も SQL で計算して再検証しました。

![Metric View で日別集計し、Genie Agents から ai_forecast v1 を実行。添付表の最小値は178.98、回答文では183.8](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/29e0a3666a053620c304c2b8eaedc8a8085928ae/articles/note/2027/202701/metric-genie/images/01-overview.png)
3月31日の点予測は、回答文が最小値とした183.8を下回っています。

## 売上の定義を変えずに日別予測に使う

たとえば、ダッシュボードと同じ売上指標で発注の参考になる日別予測を出したいとします。売上の計算式は Metric View に置き、予測用の SQL では「1日1行」にまとめます。今回の検証では、中間テーブルを保存せずに済みました。

合成データは2026年1月1日から3月25日までの84日分です。毎日少しずつ増える値に、7日周期の変動を加えました。Metric View の `daily_sales` では日付を `ds`、売上の合計を `sales` と定義しています。

次の SQL を直接実行した結果を、Genie が返す添付表との比較に使いました。共通テーブル式（CTE）の `observed` で `MEASURE(sales)` を日別に集計し、`TABLE(observed)` で予測関数に渡します。

```sql
WITH observed AS (
    SELECT ds, MEASURE(sales) AS sales
    FROM demo_predictive.scenario.daily_sales
    GROUP BY ds
)
SELECT * FROM ai_forecast(
    TABLE(observed),
    horizon => '2026-04-06', time_col => 'ds', value_col => 'sales',
    version => '1', prediction_interval_width => 0.9
)
ORDER BY ds;
```

3月26日から4月5日までの11行が返りました。**日次予測で4月5日を含めるには、`horizon` に翌日の4月6日を指定します。** 指定日は予測期間に含まれません。

2027年1月1日（日本時間）の追加検証は AWS の us-east-2 にある Serverless SQL Warehouse（2X-Small、Current）で実施しました。再現にはウェアハウスの利用、検証用カタログと Metric View の作成・参照、エージェントの作成ができる権限が必要です。

## Genie に SQL 例と期間の指示を登録する

Genie Agents API でデータソースに4つの Metric View だけを登録しました。設定の `data_sources.metric_views` にビュー名、`instructions.example_question_sqls` に質問と SQL の組、`instructions.text_instructions` に指示を入れます。

予測の SQL 例は4月1日までの7日分で、`horizon` は4月2日です。指示には「horizonは予測したい最終日の翌日。」と書きました。例と違う期間にも対応できるか、次の質問で試しました。

「daily_sales の日別売上の時系列から、2026年3月26日から4月5日までの11日分の売上を予測し、90%の予測区間とともに日別に表示してください。」

![直接実行した表との一致は、データのみ、指示のみ、SQL 例のみが各0/3、指示と SQL 例の併用が3/3](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/29e0a3666a053620c304c2b8eaedc8a8085928ae/articles/note/2027/202701/metric-genie/images/02-settings.png)
SQL 例だけの条件では、3回とも4月5日を終了境界に指定したため、添付表は4月4日で終わりました。

指示だけの条件では、生成した SQL に3回とも4月6日が登場しましたが、関数名の解決や引数の指定で失敗しました。SQL 例には関数の呼び出し方を、指示には質問に合わせて日付を変えるルールを入れるのが、今回の結果を踏まえた設定案です。

条件ごとに別のエージェントを使い、新しい会話で各3回試しました。比較したのは自動再生成を含む最終結果です。試行数が少なく、設定以外の影響も残ります。

## 回答文に使う最小値と最大値も SQL で計算する

11行がそろった回答の一つは、予測値の範囲を「183.8から202.4」と説明しました。183.8 は初日の予測値を小数第1位に丸めた値と一致します。途中で初日を下回る日がありました。

![3月26日の点予測は183.79、3月31日に最小178.98、4月4日に最大202.43](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/29e0a3666a053620c304c2b8eaedc8a8085928ae/articles/note/2027/202701/metric-genie/images/03-forecast.png)
折れ線は各日の点予測です。ここで比較する最小値と最大値は、90%予測区間の下限と上限とは別の値です。

そこで、Genie に登録した SQL 例で `ai_forecast` の結果を `predicted` という CTE に入れ、最後の `SELECT` を次の形に変更しました。ウィンドウ関数を使うと、日別の行を残したまま、全期間の数値を各行に付けられます。

```sql
SELECT *, COUNT(*) OVER () AS n_days,
    MIN(ds) OVER () AS first_day, MAX(ds) OVER () AS last_day,
    MIN(sales_forecast) OVER () AS min_sales, MAX(sales_forecast) OVER () AS max_sales
FROM predicted
ORDER BY ds;
```

指示にも「回答文は集計列を転記し、期間と日数と最小・最大を小数2桁で明記する。」と加えました。地域別の分析では、関数の出力を他のテーブルと結合せず、前後の売上と差額を回答文に含めるよう指定しました。

![回答文の数値項目を満たした件数は、11日予測が0件から3件、14日予測が2件から3件、地域別の増減が1件から3件。各条件3回](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/29e0a3666a053620c304c2b8eaedc8a8085928ae/articles/note/2027/202701/metric-genie/images/04-summary.png)
変更後の9件は、添付表もすべて直接実行の結果と一致しました。

文章の点検項目は回答取得後に決めました。予測では期間・日数・最小値・最大値、地域別では各地域の前後額と差額を確認し、省略も未達に含めました。指示と SQL 例を同時に変えたため、どちらがどの程度影響したかは分かりません。

数値が合っていても、最小値と最大値だけを根拠に「増加傾向」と説明した回答がありました。この2つの値だけでは、どちらが先に現れたかさえ分かりません。

## 地域別の増減では「売上ゼロ」と「該当なし」を分ける

`ai_top_drivers` に地域別・前後の期間別に集計した売上を渡すと、地域 A は10,000から13,000、地域 B は10,000のままでした。全体の増加額3,000がどの地域に現れたかを確認できます。施策が売上を増やしたかどうかは、この比較からは判断できません。

地域別の売上総額も異なる別の合成データ（地域 A が300行、地域 B が100行）で、明細のまま渡した場合と、集計して渡した場合を比べました。A の `support` は明細では0.75、地域と期間で集計した4行では0.50でした。地域 A の売上合計の増加額はどちらも4,500です。ここでの `support` は入力行に占める割合なので、売上増加への寄与率として読むと誤解を招きます。

注意したいのは、存在しない地域 Z を指定したときです。入力が空でも、関数は前後額がともに0の全体行を返しました。「0行なら判定不能とする」という指示では、この1行を見逃します。

単一地域を完全一致で絞るよう指示し、地域と期間で集計した `observed` に前後両方のデータがあるときだけ結果を表示する条件を、関数の出力側に加えました。

```sql
WHERE EXISTS (
    SELECT 1 FROM observed
    GROUP BY region
    HAVING COUNT(DISTINCT after_flag) = 2
)
```

変更後の地域 Z の試験では、3回とも SQL の自動再生成を各2回経て、結果は0行となり、増減は判定できないと回答しました。複数地域を一度に調べる場合、この条件は1地域でも前後がそろえば通ります。地域ごとに両期間の元データの件数を確認してください。

この変更後に通常の質問も9件再試行しました。回答文の数値項目は9件とも満たしましたが、添付表の全列が一致したのは8件でした。残る1件は、生成した SQL が最小値と最大値の補助列を小数第2位までに丸めていました。

## 回帰と分類では予測対象の NULL を残す

![予測、増減分析、回帰、分類の4関数と、Metric View から渡した行の単位](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/29e0a3666a053620c304c2b8eaedc8a8085928ae/articles/note/2027/202701/metric-genie/images/05-functions.png)
4関数とも、CTE と `TABLE` 内のサブクエリで同じ粒度に集計すると、直接実行の結果は全行一致しました。

一方、`TABLE` に Metric View 名を直接指定すると、増減分析は `MEASURE` の不足、残り3関数は実行計画の内部エラーになりました。内部エラーの原因は未確認です。

Genie でも、指示と SQL 例を登録し、質問に関数名や実行条件を加えた初回試験では、各関数1回ずつ添付表が直接実行の結果と一致しました。回帰と分類では1つの `id` に対して1行だけなので、目的変数を `MAX` で集計しても値は変わりません。正解がある100行に予測対象の2行を加え、目的変数が `NULL` の行を残しています。ここで `NULL` を除外すると、予測したい行が消えます。

## 業務で使う前に確認すること

**期間の不足は日付で検出します。** 地域 Z への対応を加えた設定で11日分を依頼し、意図的に最初の5日分だけを表示させると、不足を明示したのは3回中1回でした。日報に転記する前に、要求した日付の一覧と添付表の日付を照合し、重複や欠落があれば転記を止めます。

**予測の精度は実績と照合します。** 合成データの式を未来に延ばすと、90%予測区間に式の値が収まったのは11日予測では11日中5日、14日予測では14日中14日でした。同じ系列で期間も重なるため、この結果だけでは区間の妥当性を判断できません。発注に使うなら、複数の商品と予測開始日で過去の実績を使った検証が必要です。

定型のレポートには、添付表から計算した日数や金額を使えます。「増加傾向にある」「施策が効いた」といった解釈は、日別の推移や比較条件を担当者が確認してから載せるのがよいでしょう。

## 参考資料

[Databricks SQL の ai_forecast 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_forecast)

[Databricks SQL の ai_top_drivers 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_top_drivers)

[Databricks SQL の ai_predict_value 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_predict_value)

[Databricks SQL の ai_predict_class 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_predict_class)

#Databricks #GenieAgents #MetricView #SQL #時系列予測
