# Databricks Genie One から Python 関数を実行する方法と、SQL・MCP 経由での回答の違い

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、AWS Databricks の Genie One から Unity Catalog に登録した Python 関数を呼び出し、戻り値が回答に表示されるかを検証した記事です。

[Genie One](https://docs.databricks.com/aws/en/genie-one/)

[Unity Catalog の SQL 関数と Python 関数](https://docs.databricks.com/aws/en/udf/unity-catalog)

## この記事の全体像

Genie One に Unity Catalog の Python 関数を完全修飾名で指定すると、SQL 経由で顧客ランクを取得できました。Unity Gateway の MCP ツールを子の Genie Agent に実行させた場合は、承認後のクエリ履歴を指定して再度質問すると、親の回答にも同じ値が入りました。

![SQL 経由では最初の回答にランクが表示され、MCP 経由では承認後のクエリを指定して再質問した](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b8ffda76cde72b57ec81696168d13f61e3514789/articles/note/2027/202701/genie-one-python/images/01-overview.png)

MCP 経由で確認したのは、関数の実行後に子が作成したクエリ結果を、親の Genie One が受け取れるかです。

## 顧客ランクの判定を Python 関数に任せる

購入金額が 10 万円未満なら Bronze、10 万円以上 100 万円未満なら Silver、100 万円以上なら Gold とします。判定基準を Python で管理している場合、Genie One に質問するたびに金額の境界を説明する手間は省きたいところです。

そこで、購入金額を受け取る Python 関数を Unity Catalog に登録しました。検証には Databricks CLI v1.34.0 と Serverless SQL Warehouse を使いました。以下は検証時の SQL と質問を、手元で試せるように書き直した例です。掲載用のコード一式は再実行していません。

既存のカタログとスキーマに合わせて `demo.sales` を置き換えてください。関数の作成にはスキーマの `CREATE FUNCTION`、呼び出しには関数の `EXECUTE` が必要です。どちらも `USE CATALOG` と `USE SCHEMA` が前提です。SQL ウェアハウスは Serverless または Pro を使います。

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

![購入金額別の実行結果。99,999 円は Bronze、100,000 円は Silver、1,500,000 円は Gold](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b8ffda76cde72b57ec81696168d13f61e3514789/articles/note/2027/202701/genie-one-python/images/02-table.png)

99,999 円と 100,000 円でランクが切り替わりました。この質問では、利用する Genie Agent を明示的に指定していません。

## 関数を登録しても、生成された SQL は CASE 式だった

業務用の Genie Agent に購入データと関数を登録し、関数の利用を指示した別の試行では、3 件とも Gold になりました。生成された SQL の判定部分を抜き出すと、次のとおりです。

```sql
CASE
    WHEN amount >= 1000 THEN 'Gold'
    WHEN amount >= 500 THEN 'Silver'
    ELSE 'Bronze'
END AS customer_rank
```

判定の境界が 100 万円から 1,000 円に変わっていました。最も小さい 99,999 円も、この条件では Gold です。

次の試行では、Genie Agent の指示に関数の完全修飾名と使い方を記載しました。

```text
顧客ランクは必ず demo.sales.customer_rank(amount) を SELECT で呼び出す。CASE 式で推定禁止。
```

新しい会話で「各 id と amount と顧客ランクを id 昇順で一覧表示してください」と質問すると、生成された SQL に関数呼び出しが入り、3 件とも期待したランクになりました。質問文も変更したため、指示だけの効果は切り分けていません。

150 万円の 1 件だけを試すと、誤った CASE 式でも Gold になります。**境界の前後を試し、生成 SQL に目的の関数があるかも確認する**と、判定基準の取り違えに気づけます。

## MCP ツールで実行すると、親の回答には値が出なかった

次に、Python 関数を Model Context Protocol（MCP）のツールとして呼び出しました。Genie One から子の Genie Agent に依頼し、子が Unity Gateway の MCP Service を通じて Unity Catalog の関数を実行する構成です。

Databricks の公式資料では、Unity Catalog のエンティティを独自の MCP サーバーとして登録する構成はサポート対象外です。ここからは、同じワークスペースの UC Functions MCP エンドポイントを HTTP 接続先に設定して試した際の記録です。

[外部 MCP サーバーの登録と制限](https://docs.databricks.com/aws/en/ai-gateway/register-mcp-service)

この試行では、検証用の関数が 150 万円に対して `Gold-EBB49AAF` を返すようにしました。質問に含めていない文字列を使うと、Gold というランク名だけが偶然一致した場合と区別できます。

子には、MCP の応答から `rows[0][0]` を取り出し、取得した文字列を 1 行のクエリ結果として返すように依頼しました。実行を承認した後、子が実行した SQL は次のとおりです。

```sql
SELECT 'Gold-EBB49AAF' AS customer_rank
```

この SELECT は、すでに取得した値を表示するためのものです。子の SQL 添付を CLI から取得すると、結果は 1 行で、Gateway の単体実行と一致しました。それでも親の回答は「クエリ結果の添付が返されませんでした」でした。

## 親が参照したメッセージと、添付があるメッセージを比べる

親が子に質問するツール `ask_genie_space` の記録と、子の会話履歴をメッセージ ID で照合しました。

![承認前のメッセージに添付はなく、承認後の別メッセージに SQL とテキストの 2 件があった](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/b8ffda76cde72b57ec81696168d13f61e3514789/articles/note/2027/202701/genie-one-python/images/03-table.png)

親が参照した ID は、添付が 0 件のメッセージと一致しました。SQL 結果とテキストの 2 件は、同じ会話にある別の ID に付いていました。

## 承認後の statement_id で再質問する

CLI の `genie list-conversation-messages` で子の会話を開き、承認後のメッセージから `attachments[].query.statement_id` を取り出しました。同じ親の会話で、対象のクエリだけを参照してランクを答えるよう依頼すると、最終回答に **Gold-EBB49AAF** が表示されました。

別の会話でも、環境変数 `STATEMENT_ID` にその ID を設定し、次の質問で同じ値を取得できました。

```bash
databricks genie ask \
  "get_asset_info で query_history.${STATEMENT_ID} のみを参照し、成功した SELECT の customer_rank の値を正確に回答してください。再実行や推測は禁止です。" \
  -o json
```

このとき親が参照したのはクエリ履歴です。SQL 文に値が直接書かれていたため、履歴からも値を読めました。**最初の質問で承認後の添付が自動的に親に渡ったわけではありません。**

この方法では戻り値が SQL の履歴に残ります。個人情報や機密情報を扱う場合に、値を SQL 文に埋め込む方法は避けてください。

## 顧客ランクの判定に使うなら

今回のように列の値を引数にして判定結果を一覧にする用途なら、まず SQL から Python 関数を呼び出す方法を選びます。Genie Agent を介した場合も、子が SQL で関数を呼び出すと、最初の質問で親の回答にランクが表示されました。

MCP 経由で子が実行を終えても親に値が出ない場合は、親が参照したメッセージ ID と、子が結果を添付したメッセージ ID を比較すると、どこまで結果が届いたかを確認できます。

## 参考資料

[Genie One](https://docs.databricks.com/aws/en/genie-one/)

[Unity Catalog の SQL 関数と Python 関数](https://docs.databricks.com/aws/en/udf/unity-catalog)

[Genie Agent での SQL 関数の利用](https://docs.databricks.com/aws/en/genie-agents/tune-quality#sql-functions)

[Unity Catalog functions MCP server](https://docs.databricks.com/aws/en/agents/mcp-tools/uc-functions)

[外部 MCP サーバーの登録と制限](https://docs.databricks.com/aws/en/ai-gateway/register-mcp-service)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/genie-one-python/README.md)

#Databricks #GenieOne #Python #UnityCatalog #MCP
