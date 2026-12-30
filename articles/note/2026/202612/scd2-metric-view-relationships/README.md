# SCD Type 2 に対する Metric View のリレーションシップ

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Metric View に登録した RELATIONSHIP と、Genie が生成する結合 SQL の関係を検証します。

[Databricks 公式｜Metric View 間の RELATIONSHIP](https://docs.databricks.com/aws/en/uc-semantics/metric-views/relationships)

[Databricks 公式｜Genie の会話 API](https://docs.databricks.com/aws/en/genie-agents/conversation-api)

## この記事の全体像

Databricks の Genie は、Metric View の `RELATIONSHIP` に登録した SCD Type 2 の期間条件を、どこまで SQL に反映するのでしょうか。今回の検証では、関係を登録しても終了日時が NULL の履歴が結合されず、ランク不明の売上は参照 SQL の400に対して1,400になりました。質問に「履歴の終了日時が未設定の場合は現在も有効です」と加えると、登録の有無にかかわらず正しい内訳が得られました。

![登録の有無と質問の違いを比較した流れ](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/190f0141dc2fad7ddda314b8538e7d559a9cc080/articles/note/2026/202612/scd2-metric-view-relationships/images/01-overview.png)

同じ注文5件でも、終了日時の扱いによって売上の分類が変わりました。

## 合計は1,500のまま、Gold と Bronze が消えた

Genie に「注文時点の顧客ランク別に売上を集計してください。ランク不明の注文も含めてください。」と質問しました。

![参照SQLと補足前後のランク別売上](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/190f0141dc2fad7ddda314b8538e7d559a9cc080/articles/note/2026/202612/scd2-metric-view-relationships/images/02-sales.png)

合計は各ランクの売上から算出しました。不明に移った1,000は Gold と Bronze の各500です。

SCD Type 2 は、顧客ランクが変わるたびに有効期間の異なる行を残す方式です。ある顧客は2025年4月1日午前0時に Silver から Gold へ変わりました。切り替えの1マイクロ秒前の注文は Silver、ちょうどと1マイクロ秒後の注文は Gold に該当します。

残りの2件は、履歴が始まる前の注文と、別の顧客の Bronze の注文です。本来ランクが不明なのは、履歴開始前の400だけです。

## 終了日時が NULL のときに何が起きたか

注文と顧客履歴の Metric View 間に、次の関係を登録しました。SQL はカタログ名とスキーマ名を省略しています。

```sql
ALTER VIEW orders_mv ADD CONSTRAINT order_history
MANY TO ONE RELATIONSHIP TO history_mv AS h
ON orders_mv.customer_id = h.customer_id
    AND orders_mv.order_ts >= h.valid_from
    AND (orders_mv.order_ts < h.valid_to OR h.valid_to IS NULL);
```

登録後に `DESCRIBE TABLE EXTENDED` で条件を確認しました。ところが、Genie が生成した SQL の結合条件は次のとおりです。引用符は省略しました。

```sql
ON o.customer_id = h.customer_id
    AND o.order_ts >= h.valid_from
    AND o.order_ts < h.valid_to
```

Gold と Bronze の履歴には終了日時がありません。`o.order_ts < h.valid_to` は終了日時が NULL だと真にならず、どちらの履歴も注文に結び付きません。`LEFT JOIN` で注文自体は残るため、売上はランク不明に計上されました。

## 関係名を指定しても条件は抜けた

同じテーブルを参照する2組の Metric View を用意し、片方だけに関係を登録しました。各組を別々の Genie Space に追加し、結合の指示や SQL 例は設定していません。会話 API で毎回新しい会話を開始し、計11回、生成 SQL と実行結果を確認しました。

冒頭の質問は、関係の登録あり・なしの各環境で2回ずつ試し、4回とも `IS NULL` が抜けました。注文ごとの明細を各環境で1回ずつ求めると、どちらでも Gold の2件と Bronze の1件がランク不明になりました。

「注文時点」を指定しない質問も各1回試しました。両方とも顧客 ID だけで結合し、Silver と Gold に同じ顧客の売上が重複して入りました。ランク別の値を足すと2,500です。

登録した側だけで、関係名 `order_history` を指定して使うよう求めた1回でも、ランク不明は1,400でした。

冒頭の質問に「履歴の終了日時が未設定の場合は現在も有効です。」と補足して各環境で1回ずつ試すと、両方で次の条件が入り、参照 SQL と一致しました。

```sql
AND (o.order_ts < h.valid_to OR h.valid_to IS NULL)
```

## 実務で確認したいこと

公式資料では、RELATIONSHIP は結合条件を記録するメタデータです。今回の出力からは、Genie が内部でその情報を参照したかは分かりません。補足後の成功も各1回で、常に同じ SQL が得られる保証はありません。

注文時点のランクを共通の集計軸にするなら、Metric View の YAML の `joins` に期間条件を定義し、結合済みのランクを公開する方法があります。別途、同じ5件でこの定義を使った SQL 集計が正しいことを確認しました。この構成での Genie の応答は未検証です。

集計を検算するときは、終了日時が NULL の履歴に該当する注文と履歴開始前の注文を1件ずつ選び、履歴開始前の注文だけがランク不明に入ったかを確認すると、合計だけでは見えない誤りを見つけられます。

検証環境は Serverless SQL Warehouse（DBSQL 2026.49、UTC）です。同じ顧客の履歴期間に重複はありません。2026年12月30日（UTC）の資料確認時点で、RELATIONSHIP とクエリ実行時の Metric View 間結合はそれぞれ Beta です。

## 参考資料

[Relationships between metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/relationships)

[Use the Genie Agents API](https://docs.databricks.com/aws/en/genie-agents/conversation-api)

[Join metric views in SQL](https://docs.databricks.com/aws/en/uc-semantics/metric-views/user-joins)

[Joins in metric views](https://docs.databricks.com/aws/en/uc-semantics/metric-views/joins)

#Databricks #Genie #SQL #データ分析 #データモデリング
