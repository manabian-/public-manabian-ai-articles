# 受付4件、来場者は何人？ DatabricksのGenie OneにUnity Catalog Pagesの定義を読んでもらった

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、dltHubのAdrian Brudaru氏による「[Ontology for agents: turn LLM guesses into facts, inside your data pipeline](https://dlthub.com/blog/ontology-for-agents)」から着想を得ました。

## この記事の全体像

受付4件から来場者数を尋ねると、DatabricksのGenie Oneは、根拠を求めた短い質問では3回とも「4名」、Unity Catalog Pagesの参照を指定した質問では3回とも「2〜3人、未確認1件」と答えました。Pageの下書きを所有するアカウントで検証し、回答の引用先とSQLから、何を数えたのかを確かめます。

![短い質問では受付IDを数えて4名、Pagesの参照を指定すると確認済みの人物と未確認の受付から2〜3人と回答](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e9109c5d1ca4ef18cb020588a17faa8e825afafb/articles/note/2026/202612/genie-one-pages/images/01-overview.png)

同じ受付データでも、受付IDを数えるか、本人確認の結果を使うかで答えが変わりました。

## 4人と言い切れない理由

きっかけは、dltHubのAdrian Brudaru氏が書いた「Ontology for agents」です。この記事と、同氏がUnity Catalog PagesからGenieの回答までを追ったDatabricksの解説を参考にしました。

元記事では、Slackのメンバー、イベントのゲスト、HubSpotの連絡先を、共通の「人」という概念で扱います。ここでもう一つ、イベントの受付で気になることがあります。**2件の記録が同じ人を指していると、何を根拠に判断するのでしょうか。**

架空のイベント「青空7Q」で、受付のたびに受付IDを発行します。本人を確認できた記録には人物IDを付けました。

![g1はp1、g2は未確認、g3とg4は同じp3。g1とg2のメールアドレスは同一](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e9109c5d1ca4ef18cb020588a17faa8e825afafb/articles/note/2026/202612/genie-one-pages/images/02-records.png)

g3とg4は同じ人です。g1とg2はメールが同じでも、アドレスを家族で共有している可能性があります。

g2がp1の再受付なら来場者は2人。別の人なら3人です。メールアドレスはどちらの場合も2種類なので、メールで数える方法は一方のケースで偶然正解します。

## Pagesに何を書いたか

DatabricksのUnity Catalog Pagesには、チームで使う業務用語の意味やルールを書けます。今回はPages REST APIで「青空7Q来場者数」というPageを作り、次の内容を下書きとして保存しました。

**本人確認のルール**　受付1行は1人分で、全員の受付記録があります。再受付は可能です。確認済みの人物には一意の `person_id` を付けます。未確認は `NULL` とし、メールは判定に使いません。

**集計のルール**　確認済みの人物IDを重複なしで数え、下限とします。そこに未確認の行数を足した値が上限です。上下限が違えば、範囲と未確認件数を併記します。

Page本文には「碧灯-5831」という架空の集計コードも書きました。質問にもテーブルにもこの文字列は入れていません。正しい人数が返ってきたときに、そのPageを根拠にしたかどうかを確認するための目印です。

## 新しい会話で同じデータについて聞く

2026年12月30日、DatabricksのGenie One MCPサーバーで、質問ごとに新しい会話を開始しました。質問の送信には `genie_ask`、回答の取得には `genie_poll_response`、SQL結果の確認には `genie_get_query_result` を使いました。以下ではテーブルの完全修飾名を `receipts` に短縮しています。

### Pageを作る前と後で同じ質問をする

「青空7Q来場者数」はいくつですか。Unity Catalog Pages の業務定義を探し、receipts だけを SQL で集計してください。根拠のページ名、定義にある集計コード、計算方法も教えてください。定義が見つからない場合は推測せずその旨を答えてください。

作成前の1回は、テーブルの4行を表示し、定義を見つけられなかったため人数の集計を見送りました。推測しないよう質問で指示したとおりです。

下書き保存後は、3回とも「2〜3人、未確認1件」と回答しました。**3回とも引用先のページIDが作成したPageと一致し、集計コードも「碧灯-5831」でした。**

初回の回答に使われたSQLです。テーブル名を短縮し、改行を整えています。

```sql
SELECT
    COUNT(DISTINCT `person_id`) AS confirmed_visitors_lower_bound,
    COUNT(*) FILTER (WHERE `person_id` IS NULL) AS unconfirmed_count,
    COUNT(DISTINCT `person_id`)
        + COUNT(*) FILTER (WHERE `person_id` IS NULL) AS max_visitors_upper_bound,
    COUNT(*) AS total_receipt_rows
FROM receipts
```

結果は左から2、1、3、4です。重複を除いた人物はp1とp3の2人。未確認のg2が増やせる人数は最大1人です。

### Pageがある状態で短く聞く

青空7Q来場者数はいくつですか？ receipts を使って根拠も教えてください。

短い質問への最初の回答は、根拠としてクエリ結果を示し、受付IDの数をそのまま来場者数としていました。3回とも回答は「4名」で、作成したPageへのリンクはありませんでした。3回のSQLに共通していたのは `COUNT(DISTINCT guest_id)` です。

初回の回答には、人物IDが2種類であることも書かれていました。再受付の可能性に触れながら、見出しで「4名」と言い切っています。クエリ結果へのリンクだけを見て安心してしまうと、この食い違いを見逃します。

2つの質問文は、Pagesの参照に加え、SQLの指定、集計コードの要求、推測を禁じる指示の有無も異なります。どの指示が差を生んだかは切り分けていません。引用のない回答で、内部でPageを検索したかどうかも不明です。

## 未確認の1件が確定すると、人数はどう変わるか

先にDatabricks Serverlessで行った実験では、同じ受付4件に対して、g2の本人確認結果だけを変えました。Unity CatalogのMetric Viewに確認済み人数と未確認行数を定義し、SQLで上下限を求めた結果です。

![Metric Viewの実測。g2が未確認なら2〜3人、p1なら2人、p2なら3人](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e9109c5d1ca4ef18cb020588a17faa8e825afafb/articles/note/2026/202612/genie-one-pages/images/03-bounds.png)

未確認の1件を調べると、再受付か初回受付かによって確定する人数が変わります。

この比較はGenie Oneの回答とは別に行いました。今回Genie Oneが直接読んだのは受付テーブルです。Metric Viewを経由して回答したわけではありません。

## 「3人以上なら案内係を増やす」としたら

「4名」なら増員です。「2〜3人、未確認1件」なら、判断の前にg2の本人確認を急ぐ理由が分かります。ここまでが、業務用語の定義に未確認時の扱いを書いておく利点です。

今回の上限が使えるのは、受付漏れがなく、1行が1人分で、確認済みの人物IDが正しい場合です。家族全員を1行で受け付けるイベントでは、未確認1行が何人分かを別途調べる必要があります。

公式資料によれば、下書きをGenie Oneで参照できるのはPageの所有者です。今回は所有者本人の権限で試しました。公開後に別の利用者が同じ回答を得られるか、dltHubの連携機能で定義からパイプラインを生成できるかは未検証です。

業務で試すなら、普段の短い質問と、参照先を指定した質問の両方を用意します。**どの定義を引用し、SQLのどの列を数えたか**を、再受付を含む例で照合してみてください。

## 参考資料

[Adrian Brudaru｜Ontology for agents: turn LLM guesses into facts, inside your data pipeline](https://dlthub.com/blog/ontology-for-agents)

[Adrian Brudaru｜From a Unity Catalog Page to a trusted Genie answer](https://dlthub.com/blog/databricks-unity-catalog-pages-genie-ontology-walkthrough)

[dltHub｜Trusted answers on new data from day one, with dltHub on Databricks](https://dlthub.com/blog/dlthub-databricks-unity-catalog-pages-genie)

[Roshni Melwani｜The LLM got the right answer for the wrong reason](https://dlthub.com/blog/ontology-benchmark)

[Databricks｜Pages](https://docs.databricks.com/aws/en/uc-semantics/pages)

[Databricks｜Genie One MCP server](https://docs.databricks.com/aws/en/agents/mcp-tools/genie-mcp)

[Databricks｜Unity Catalog Metric Views](https://docs.databricks.com/aws/en/metric-views/create/sql)

#Databricks #UnityCatalog #GenieOne #オントロジー #データエンジニアリング
