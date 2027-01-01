# Statement Execution API で取得結果の切り捨てを検知する方法

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks SQL の集計結果を Python で受け取るとき、SQL の `LIMIT` と Statement Execution API の `row_limit` で何が変わるかを調べます。

[Databricks 公式リファレンス｜Statement Execution API v1](https://docs.databricks.com/api/statement-execution/v1/statement-execution)

## この記事の全体像

SQL の `LIMIT 3` と API の `row_limit=3` はどちらも実行に成功し、3行が返り、金額の合計は30でした。10行のうち7行が API の上限で切り捨てられたか、何を見れば分かるでしょうか。

**SQL の `LIMIT 3` では `manifest.truncated` が false、API の `row_limit=3` では true** でした。上限を元の件数と同じ10にすると false でした。件数が上限と一致するだけで警告を出すと、全件を取得できた場合にも警告が出ます。

![制限なし、SQL LIMIT 3、API の上限3と10の合計値と切り捨てフラグ](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/35d32d10a46b1c099a0ddf593a49e62ccfc7f8eb/articles/note/2027/202701/statement-row-limit/images/01-overview.png)

## SQL が返す行と API が渡す行

公式リファレンスによると、`truncated` は API の行数上限またはバイト数上限により結果が切り捨てられたかを示します。SQL に書いた `LIMIT` は、そもそも SQL が返す結果を絞ります。

2027年1月1日（日本時間）、AI エージェントが AWS の既存の Serverless SQL Warehouse（`warehouse_type` は PRO、リージョン未記録）で、Databricks SDK for Python 0.180.0 を使いました。`current_version().dbsql_version` は 2026.49 です。認証済みで Databricks SQL の利用権と Warehouse の CAN USE が必要です。実テーブルを読む場合はデータへのアクセス権限も必要です。今回は既存テーブルを読まず、次の SQL で ID が0から9、金額が0から90の10行を作りました。

```sql
SELECT id, id*10 AS amount FROM range(10) ORDER BY id
```

v1 の `POST /api/2.0/sql/statements` に `INLINE` と `JSON_ARRAY` を指定しました。B と F だけ SQL の末尾に LIMIT を加え、API の上限がないときはリクエストから `row_limit` を省きました。

## 6通りの実測結果

事前に、API の上限が SQL の結果件数を下回る C だけで切り捨てが起こると予想しました。全ケースが `SUCCEEDED` で、いずれも1回のポーリングで完了を確認しました。

| 条件 | SQL LIMIT | row_limit | truncated | total_row_count | 取得行数 | 金額合計 |
|---|---:|---:|---|---:|---:|---:|
| A | なし | なし | false | 10 | 10 | 450 |
| B | 3 | なし | false | 3 | 3 | 30 |
| C | なし | 3 | true | 3 | 3 | 30 |
| D | なし | 10 | false | 10 | 10 | 450 |
| E | なし | 11 | false | 10 | 10 | 450 |
| F | 2 | 3 | false | 2 | 2 | 10 |

予想どおり C だけが true でした。今回の INLINE・1チャンクの観測で、C の `total_row_count` は切り捨て前の10ではなく、取得した3と同じ値です。件数を照合しても、合計450のはずのレポートに30を載せてしまう危険が残ります。一方で B と F は SQL が求めた全行を取得できています。全件集計のつもりで SQL に LIMIT を残したミスは、このフラグでは検知できません。

## 切り捨てや判定不能のときは集計を止める

以下の2関数は実行時と同じです。認証と呼び出し例は公開用に変更し、変更後のコードでも6条件を再実行しました。C だけで `truncated` の例外を捕捉し、ほかの5条件は表と同じ件数・合計になりました。SDK の `api_client.do` で JSON を辞書として受け取り、キーが存在する場合だけその値を残しました。6件すべてに `truncated` がありました。公式資料で省略時の既定値を確認できなかったため、次の関数は省略時と null の場合に判定不能として例外を送出します。これは全件が必要な処理での設計判断です。

**`query` だけでは、切り捨てられた結果も返ります。全件の集計が必要なら、集計前に必ず `require_complete` を呼んでください。**

```python
import time
from databricks.sdk import WorkspaceClient

PATH = "/api/2.0/sql/statements"
SQL = "SELECT id, id*10 AS amount FROM range(10) ORDER BY id"


def query(api, warehouse_id, sql, row_limit=None):
    body = dict(
        warehouse_id=warehouse_id,
        statement=sql,
        disposition="INLINE",
        format="JSON_ARRAY",
        wait_timeout="0s",
    )
    if row_limit is not None:
        body["row_limit"] = row_limit
    deadline = time.monotonic() + 90
    obj = api.do("POST", PATH, body=body)
    base = PATH + "/" + obj["statement_id"]
    polls = 0
    while obj["status"]["state"] in ("PENDING", "RUNNING"):
        if time.monotonic() >= deadline:
            raise TimeoutError("poll deadline")
        time.sleep(0.5)
        obj = api.do("GET", base)
        polls += 1
    status = obj["status"]["state"]
    if status != "SUCCEEDED":
        raise RuntimeError(status)
    m = obj["manifest"]
    part = obj["result"]
    rows = []
    for i in range(m["total_chunk_count"]):
        if part.get("chunk_index", 0) != i:
            raise ValueError("chunk order")
        rows.extend(part.get("data_array", []))
        nxt = part.get("next_chunk_index")
        if nxt is None:
            if i + 1 != m["total_chunk_count"]:
                raise ValueError("missing chunk")
            break
        if nxt != i + 1 or nxt >= m["total_chunk_count"]:
            raise ValueError("invalid chunk")
        part = api.do("GET", f"{base}/result/chunks/{nxt}")
    if len(rows) != m["total_row_count"]:
        raise ValueError("row count mismatch")
    return (
        {
            k: m[k]
            for k in ("total_chunk_count", "total_row_count", "truncated")
            if k in m
        },
        rows,
        status,
        polls,
    )


def require_complete(manifest):
    if manifest.get("truncated") is True:
        raise ValueError("truncated")
    if manifest.get("truncated") is not False:
        raise ValueError("unknown")


# 認証を設定し、利用する SQL Warehouse の ID を環境変数から取得する
import os

client = WorkspaceClient()
warehouse_id = os.environ["DATABRICKS_WAREHOUSE_ID"]
for suffix, limit in [
    ("", None), (" LIMIT 3", None), ("", 3),
    ("", 10), ("", 11), (" LIMIT 2", 3),
]:
    m, rows, status, polls = query(client.api_client, warehouse_id, SQL + suffix, limit)
    try:
        require_complete(m)
    except ValueError as exc:
        print(suffix, limit, status, m, str(exc))
        continue
    print(suffix, limit, status, m, len(rows), sum(int(r[1]) for r in rows))
```

検証時は比較表を作るため、例外を捕捉した C でも取得行数と合計を記録しました。上の呼び出し例では C の集計をスキップします。空の辞書と null を渡したときの `unknown` はローカルの対照試験で確認しました。90秒はポーリング継続の判定に使います。個々の通信時間を含む厳密な制限や SQL のキャンセルは別途必要です。この例で例外を捕捉して次の条件へ進むのは、判定関数がエラーを返した場合だけです。`query` 内の実行失敗や期限超過、件数不一致では処理全体が止まります。これらの障害経路は試していません。運用でキャンセルや原因調査を行う場合は、実行 ID やエラー情報をアクセス制限した場所で管理してください。

## 切り捨てのない結果が2チャンクに分かれた例

6ケースはすべて1チャンクでした。追加試験も既存の Serverless SQL Warehouse で実行しました。追加の記録には個別の実行日時や SQL バージョンがなく、同じ Warehouse かどうかも照合していません。次の SQL で1行ごとに1,024文字の列を追加し、同じ `query` を上限なしで実行しました。

```sql
SELECT id, repeat('x', 1024) AS payload FROM range(6000) ORDER BY id
```

2チャンクに分かれ、`truncated` は false でした。`next_chunk_index` をたどると6,000行がそろい、各行で ID が0からの連番であり、かつ文字列長が1,024であることを一括判定した結果は true でした。判定には次の式を使いました。空の結果でも `all` は true になるので、想定した6,000行を取得できたことと合わせて確認します。

```python
all(int(r[0]) == i and len(r[1]) == 1024 for i, r in enumerate(rows))
```

分割されたデータは続きを取得できます。API が上限で落とした行は、同じ結果の次チャンクを探しても復元できません。

さらに同じ形の SQL で `range(6000)` を `range(13000)` に替え、API の `row_limit` に12,000を指定しました。3チャンクすべてを取得しても、`total_row_count` と実際の取得件数はともに12,000で、`truncated` は true でした。つまり、続きがなくなったことと、SQL の結果をすべて読み出せたことは別々に確認する必要があります。

この実装は小規模な結果をメモリに保持します。バイト数上限の境界や大規模なダウンロードは検証していません。今回作成した永続オブジェクトはありません。

## v2 の確認範囲と参考資料

2027年1月1日参照。v1 と v2 の公開日・更新日は不明です。

- [Statement Execution API v2](https://docs.databricks.com/api/statement-execution/v2/statement-execution) は Public Preview の表記があり、公式の対象は Lakehouse//RT です。同じ条件で稼働中の Serverless SQL Warehouse を選び、ID をパスに含む v2 の POST に A の SQL を渡すと HTTP 200、SUCCEEDED でした。Lakehouse//RT の有効状態は確定できず、v2 の切り捨て動作は未検証です。
- [Statement Execution API のチュートリアル](https://docs.databricks.com/aws/en/dev-tools/sql-execution-tutorial) は2026年12月28日更新です。
- [Databricks SDK for Python のリリース履歴](https://github.com/databricks/databricks-sdk-py/releases) で使用した [0.180.0](https://github.com/databricks/databricks-sdk-py/releases/tag/v0.180.0) の公開日は2026年12月22日です。

#Databricks #DatabricksSQL #Python #API #データ品質
