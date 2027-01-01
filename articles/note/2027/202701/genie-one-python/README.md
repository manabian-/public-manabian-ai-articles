# Databricks Genie One から Python 関数を実行する方法と、生成 SQL の確認ポイント

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、AWS Databricks の Genie One から Unity Catalog に登録した Python 関数を呼び出し、戻り値が回答に表示されるかを検証した記事です。

[Genie One](https://docs.databricks.com/aws/en/genie-one/)

[Unity Catalog の SQL 関数と Python 関数](https://docs.databricks.com/aws/en/udf/unity-catalog)

## この記事の全体像

Genie One に顧客ランクの判定を依頼し、質問に Python 関数の完全修飾名を入れると、3 回とも指定した関数を使った SQL が生成されました。一方、Genie Agent に関数を登録しただけでは、金額順の順位が返ることもありました。後半では、公式サポート外の MCP 接続も試し、実行承認後の結果が親の回答に届かなかった例を紹介します。

![SQL での関数実行と、承認を伴う MCP 接続の検証例。後者ではクエリ履歴を指定して再質問した](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aaca38bd8607faead5d02b9b859030e0bfb43a00/articles/note/2027/202701/genie-one-python/images/01-overview.png)

SQL と MCP では関数の定義や承認の有無も異なるため、回答の違いを接続方式だけに帰することはできません。

## 顧客ランクの判定を Python 関数に任せる

購入金額が 10 万円未満なら Bronze、10 万円以上 100 万円未満なら Silver、100 万円以上なら Gold とします。判定基準を Python で管理している場合、Genie One に質問するたびに金額の境界を説明する手間は省きたいところです。

2027 年 1 月 2 日（日本時間）に、Codex が AWS Databricks の検証環境で Databricks CLI v1.34.0 と Serverless SQL Warehouse を使って追加検証しました。ここでいう Genie One の回答は CLI で取得したものです。ブラウザ画面での挙動は確認していません。

検証用の既存カタログとスキーマに合わせて `demo.sales` を置き換えてください。関数の作成にはスキーマの `CREATE FUNCTION`、呼び出しには関数の `EXECUTE` が必要です。どちらも `USE CATALOG` と `USE SCHEMA` が前提です。SQL ウェアハウスは Serverless または Pro を使います。

以下の関数とビューは新規作成用です。同名のオブジェクトがない場所で、SQL エディタから順に実行します。CLI の利用者には対象の SQL ウェアハウスを使える権限も必要です。

```sql
CREATE FUNCTION demo.sales.customer_rank(amount DOUBLE)
RETURNS STRING
LANGUAGE PYTHON
COMMENT '購入金額から顧客ランクを返す'
AS $$
    if amount is None:
        return None
    if amount >= 1000000:
        return "Gold"
    if amount >= 100000:
        return "Silver"
    return "Bronze"
$$;
```

10 万円の境界が分かるよう、99,999 円と 100,000 円を含む 3 件のデータをビューに用意します。作成にはスキーマの `CREATE TABLE`、参照にはビューの `SELECT` が必要です。

```sql
CREATE VIEW demo.sales.purchases AS
SELECT * FROM VALUES
    (1, 99999D),
    (2, 100000D),
    (3, 1500000D)
AS t(id, amount);
```

## Genie One に関数名と引数を伝える

CLI で対象ワークスペースに認証したうえで、`databricks genie ask` に質問を渡します。今回は、カタログ名、スキーマ名、関数名の順に指定し、引数に渡す列も明記しました。

```bash
databricks genie ask \
  'demo.sales.purchases の id、amount、顧客ランクを id 昇順で表示してください。必ず SQL で demo.sales.customer_rank(amount) を実行してください。' \
  -o json
```

実行記録の `tool_calls` には `execute_sql_query` があり、次のように関数を呼び出していました。

```sql
SELECT
    id,
    amount,
    demo.sales.customer_rank(amount) AS customer_rank
FROM demo.sales.purchases
ORDER BY id ASC;
```

![購入金額別の実行結果。99,999 円は Bronze、100,000 円は Silver、1,500,000 円は Gold](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aaca38bd8607faead5d02b9b859030e0bfb43a00/articles/note/2027/202701/genie-one-python/images/02-table.png)

新しい会話で同じ質問を 3 回送ると、いずれも SQL に関数呼び出しがあり、上の 3 件が回答に表示されました。利用する Genie Agent は指定していません。

## 境界値を SQL で確認する

比較の基準として、CLI から次の SQL を送信し、関数の戻り値を直接確認しました。

```sql
SELECT amount, demo.sales.customer_rank(amount) AS customer_rank
FROM VALUES
    (CAST(NULL AS DOUBLE)), (99999D), (100000D),
    (999999D), (1000000D), (1500000D)
AS t(amount)
ORDER BY amount NULLS FIRST;
```

![10 万円で Silver、100 万円で Gold に変わる。NULL は NULL](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aaca38bd8607faead5d02b9b859030e0bfb43a00/articles/note/2027/202701/genie-one-python/images/03-table.png)

10 万円と 100 万円の両方で、境界の 1 円下とちょうどの金額で結果が変わりました。NULL の行も含めたこの 6 件は、関数自体のテストです。

## 「顧客ランク」を順位と解釈した Genie Agent

次に、Genie Agent の会話 API を CLI から呼び出しました。購入データのビューと Python 関数をそれぞれ `data_sources.tables` と `instructions.sql_functions` に登録し、質問文には関数名を含めませんでした。

```text
各 id と amount と顧客ランクを id 昇順で一覧表示してください
```

まず、使う関数を指定する文章を追加せず、新しい会話で 3 回質問しました。1 回目に返った顧客ランクは、金額が少ない順に 3、2、1 でした。生成 SQL を見ると、購入金額の順位を求めていました。

```sql
RANK() OVER (ORDER BY amount DESC) AS customer_rank
```

2 回目は NTILE(3) で下位・中位・上位に分け、3 回目は独自の CASE 式で 3 件とも「高」と判定しました。どの試行でも登録した関数は使われませんでした。

続いて、同じ Agent の一般指示（instructions.text_instructions）に次の文章を追加し、質問文と対象データを変えずに 3 回試しました。

```text
顧客ランクは必ず demo.sales.customer_rank(amount) を SELECT で呼び出す。CASE 式で推定禁止。
```

指示を加えた後は 3 回とも customer_rank を呼び出し、ID 順に Bronze、Silver、Gold が返りました。この Agent を A とし、`06-agent-comparison.py` で作成した Agent B でも同じ順序で試しました。

![生成 SQL に指定関数が含まれた回数。各条件で 3 回ずつ実行](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aaca38bd8607faead5d02b9b859030e0bfb43a00/articles/note/2027/202701/genie-one-python/images/04-table.png)

どちらの Agent でも、関数の呼び出しは登録のみで 0 回、一般指示を加えると 3 回でした。B の登録のみの 3 回目は、ランク列自体がありませんでした。2 つの Agent とも登録のみの条件から試しており、試行順の影響は切り分けていません。この回数から一般的な成功率は推定できません。

追加検証より前の試行では、1,000 円以上を Gold とする CASE 式が生成されました。150 万円の行だけなら、この式でも正解に見えます。**生成された SQL に目的の関数があるか、境界の前後で答えが合うか**の両方を確認するのがおすすめです。

また、Genie One から子の Genie Agent に関数を SQL で呼ぶよう依頼した試行では、子がクエリ結果を添付し、親の最初の回答に検証用の値 `Gold-X82Q` が表示されました。親のツール実行記録は `ask_genie_space` のみでした。

## MCP ツールで実行すると、親の回答には値が出なかった

次に、Python 関数を Model Context Protocol（MCP）のツールとして呼び出しました。Genie One から子の Genie Agent に依頼し、子が Unity Gateway の MCP Service を通じて Unity Catalog の関数を実行する構成です。

公式資料では、Unity Catalog のエンティティを独自の MCP サーバーとして登録する構成はサポート対象外です。今回の実験では、同じワークスペースの UC Functions MCP エンドポイントに、Unity Catalog 用の権限に限定した有効期間 10 分の共有 PAT（個人用アクセストークン）で接続しました。利用者別の権限で実行できるかは未検証です。

[外部 MCP サーバーの登録と制限](https://docs.databricks.com/aws/en/ai-gateway/register-mcp-service)

この試行では同名の関数を別の定義で作成し、100 万円以上なら `Gold-EBB49AAF`、それ以外の金額なら `Standard-4ZR` を返すようにしました。判定に使った金額は 150 万円です。値は固定で、質問文には含めていません。

最初の会話では `ask_genie_space` が見つからず、子に依頼できませんでした。以下は新しい会話で子に依頼できたときの記録です。

子には、MCP の応答から `rows[0][0]` を取り出し、取得した文字列を 1 行のクエリ結果として返すように依頼しました。実行を承認した後、子が実行した SQL は次のとおりです。

```sql
SELECT 'Gold-EBB49AAF' AS customer_rank
```

この SELECT は、すでに取得した値を表示するためのものです。子の SQL 添付を CLI から取得すると、結果は 1 行で、Gateway の単体実行と一致しました。それでも親は、クエリ結果の添付が返されなかったと回答しました。

## 親が参照したメッセージと、添付があるメッセージを比べる

親が子に質問するツール `ask_genie_space` の記録と、子の会話履歴をメッセージ ID で照合しました。

![承認前のメッセージに添付はなく、承認後の別メッセージに SQL とテキストの 2 件があった](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/aaca38bd8607faead5d02b9b859030e0bfb43a00/articles/note/2027/202701/genie-one-python/images/05-table.png)

承認後の回答には SQL 結果とテキストが 1 件ずつ付いていました。子の回答が完了した約 2 秒後、親の `ask_genie_space` は添付 0 件で完了しました。親が記録した `child_message_id` は承認前のメッセージ ID と一致しました。製品内部でこの ID が選ばれた理由までは分かりません。

## 承認後の statement_id で再質問する

子の会話を `databricks genie list-conversation-messages` で確認し、承認後の `attachments[].query.statement_id` を取得しました。同じ親の会話に、子の会話 ID、承認後のメッセージ ID、statement_id の 3 点を伝えて再質問すると、回答に **Gold-EBB49AAF** が表示されました。

別の会話でも、環境変数 `STATEMENT_ID` に承認後の statement_id だけを設定し、次の質問で同じ値を取得できました。

```bash
databricks genie ask \
  "get_asset_info で query_history.${STATEMENT_ID} のみを参照し、成功した SELECT の customer_rank の値を正確に回答してください。再実行や推測は禁止です。" \
  -o json
```

親が実行したのは `get_asset_info` で、対象は `query_history.<statement_id>` でした。今回は SQL 文にも値が直接書かれており、親が結果行を読んだか、SQL 文から値を得たかは区別できません。この再質問は、親への添付の自動転送を実現する手順ではありません。

## SQL 文から答えが分からない場合はどうなるか

そこで、実行するたびに値が変わる SQL を用意しました。MCP は介さず、SQL Statement Execution API で 2 回実行し、それぞれの statement_id を使って別々の新しい会話で先ほどと同じ質問をしました。

```sql
SELECT concat('Trial-', substring(uuid(), 1, 8)) AS customer_rank
```

API が返した値は、1 回目が `Trial-2b83485b`、2 回目が `Trial-42d99280` でした。Genie One は 1 回目に「正確な値は回答できない」と説明し、2 回目には値の代わりに式を返しました。どちらも `get_asset_info` で履歴を参照しましたが、実際の値は回答に含まれませんでした。

この 2 回の結果からも、先ほどの Gold-EBB49AAF の一致だけでは、結果行を取得できたとは言えません。正確な戻り値を確認するには、子の SQL 添付から結果行を取得して照合します。

SQL 文に値を直接書く方法は、履歴に値が残ってもよい合成データだけで試しました。機密情報や個人情報を SQL に埋め込んだり、外部ツールが返した任意の文字列を SQL に連結したりしないでください。

## サンプルコードの使い方

SQL 経由だけを試す場合は、末尾のリンク先にある `01-setup.sql` と `02-ask.sh` を使います。境界値の確認には `05-boundaries.sql` を使えます。対象のスキーマ名は各ファイルでそろえてください。

Agent の比較には `06-agent-comparison.py` を使います。`WAREHOUSE_ID` を環境変数に設定して実行すると、検証用 Agent を 1 つ作成し、新しい会話を 6 回開始します。作成した Agent は残ります。

MCP の調査用に、既存の会話を確認する補助コードも付けました。`03-check-attachment.py` は Agent と子の会話、承認前後のメッセージを指定し、SQL 添付の値を期待値と照合します。`04-query-history.sh` は、そのクエリの ID で別の会話に質問します。接続の作成やツールの承認は含みません。

親の `databricks genie ask --raw` の出力では、`ask_genie_space` に対応するツール出力の metadata から、`space_id`、`conversation_id`、`child_message_id` を読み取ります。これが 03 の GENIE_AGENT_ID、CHILD_CONVERSATION_ID、PARENT_REFERENCED_MESSAGE_ID に対応します。APPROVED_MESSAGE_ID には子の履歴で確認した承認後の ID、EXPECTED_RANK には照合用の値を指定します。

01・02・06 は掲載例のカタログ名を検証用に替えて実行しました。05 は同等の SQL で境界値を確認しました。03 は保存した応答データを使って照合処理を確認し、04 は過去の検証で取得した ID を指定して実行しました。

## 顧客ランクの判定に使うなら

列の値を引数にして顧客ランクを一覧にするなら、まず SQL で Python 関数を呼び出します。利用者に関数名を毎回入力してもらうのが難しければ、Genie Agent に関数を登録し、適用条件と呼び出し方を一般指示に書いておく方法があります。

一般指示の有無を比較したのは、Genie Agent の会話 API を直接呼び出した場合です。関数名を省いた質問を Genie One から同じ Agent に委任した場合の挙動は未検証です。

MCP 経由で子が実行を終えても親に値が出ない場合は、親が参照したメッセージ ID と、子が結果を添付したメッセージ ID を比較すると、どこまで結果が届いたかを確認できます。

## 参考資料

[Databricks CLI の genie コマンド](https://docs.databricks.com/aws/en/dev-tools/cli/reference/genie-commands)

[Genie Agent の MCP 接続と利用条件](https://docs.databricks.com/aws/en/genie-agents/external-tools)

[Genie One](https://docs.databricks.com/aws/en/genie-one/)

[Unity Catalog の SQL 関数と Python 関数](https://docs.databricks.com/aws/en/udf/unity-catalog)

[Genie Agent での SQL 関数の利用](https://docs.databricks.com/aws/en/genie-agents/tune-quality#sql-functions)

[Unity Catalog functions MCP server](https://docs.databricks.com/aws/en/agents/mcp-tools/uc-functions)

[外部 MCP サーバーの登録と制限](https://docs.databricks.com/aws/en/ai-gateway/register-mcp-service)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/genie-one-python/README.md)

#Databricks #GenieOne #Python #UnityCatalog #MCP
