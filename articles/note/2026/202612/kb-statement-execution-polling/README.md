# Databricks SQL Statement Execution API の非同期実行とポーリングを検証する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL Statement Execution API で SQL を実行し、応答が返った時点でどこまで成功を判断できるか検証します。

[SQL 実行チュートリアル](https://docs.databricks.com/aws/en/dev-tools/sql-execution-tutorial) ・ [実行要求](https://docs.databricks.com/api/workspace/statementexecution/executestatement) ・ [状態と結果の取得](https://docs.databricks.com/api/workspace/statementexecution/getstatement)

## この記事の全体像

HTTP 200 を受けたら集計結果を渡せるでしょうか。今回の6件はすべて200でしたが、非同期の集計はまだ待機中で、構文を誤った SQL は失敗していました。HTTP、SQL の実行状態、取得できた行の順に確認します。

![range(100) の集計を非同期で依頼。POST で送信 → HTTP 200、状態は PENDING。GET で追跡 → 1回目で SUCCEEDED。成功時に結果を照合 → 100行分の合計 4,950 を確認](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9d2a3d943423103d3c118b37b10c610ad991164b/articles/note/2026/202612/kb-statement-execution-polling/images/01-overview.png)

100行の集計と構文エラーで、HTTP応答、SQLの終了状態、結果取得を区別します。

|入力|POST の応答|次の操作と実測|
|---|---|---|
|100行を集計、待機0秒|200、PENDING|GET 1回で成功、合計4,950|
|構文の誤り、既定10秒|200、FAILED|構文を修正する。結果は取得できない|
|条件に合う行なし、既定10秒|200、SUCCEEDED|結果は空の配列|

失敗を空配列に置き換えると、SQL の異常を見落とします。成功して0行でも、上流データの到着状況は別に確認してください。

## 待機中の SQL をどう追うか

[Knowledge Base の事例](https://kb.databricks.com/dbsql/query-timeout-due-to-inactivity-error-when-using-the-sql-execution-api)では、待機中の SQL を追跡せずに接続を閉じると、非アクティブによるタイムアウトに至る場合があります。2025年2月7日は KB の最終公開日です。今回は長時間の放置を避け、推奨されている状態取得の手順を試しました。

現行の API では、`POST /api/2.0/sql/statements` が応答を待つ時間を `wait_timeout` で指定します。省略時は10秒、正の指定は5〜50秒です。`0s` は実行完了を待ちません。`CONTINUE` は待機時間が過ぎても SQL を続行する指定で、既定値です。

`PENDING` または `RUNNING` なら、応答の `statement_id` で `GET /api/2.0/sql/statements/{statement_id}` を繰り返します。POST の再送は別の実行を作るおそれがあります。`SUCCEEDED` なら結果を確認し、`FAILED` と `CANCELED` は失敗と取り消しに分けます。`CLOSED` は実行成功後に結果を取得できなくなった状態です。

## 合成データと実行条件

2026年12月31日 JST に AI エージェントが AWS 上の稼働中の Serverless SQL Warehouse（Databricks SQL 2026.49）で実行しました。Databricks SQL の利用資格と Warehouse の CAN USE が必要です。0〜99の整数を作るため、既存テーブルへの権限は使いません。クラスターの Runtime や Edition 間の違いは試していません。

```sql
SELECT
    COUNT(*) AS row_count,
    SUM(id) AS total,
    MIN(id) AS min_id,
    MAX(id) AS max_id
FROM range(100)
```

A〜C の期待値は1行で、順に100、4,950、0、99です。D では `:limit_value` に INT 型の10を渡し、0〜9の10件を集計した1行、合計45を期待しました。E は `SELEC 1` の構文エラー、F は負数に絞った空の結果が期待値です。

## HTTP、状態、戻り値の照合

同じ6条件を3巡し、全件で期待値と一致しました。1巡目の後にキャンセル失敗時の例外処理を、2巡目の後にキャンセル応答が空の場合の処理を修正しました。どちらも今回の6条件では通らない分岐です。表は掲載コードを使った3巡目の POST 直前から結果確認までの秒数で、GET 前の待機を含みます。状態は左端が POST、矢印の先が GET の応答です。

|ケース|HTTP|状態|GET 回数|結果|秒|
|---|---|---|---|---|---|
|A 省略|200|SUCCEEDED|0|100, 4950, 0, 99|0.624|
|B 0s|200|PENDING → SUCCEEDED|1|100, 4950, 0, 99|1.552|
|C 5s と CONTINUE|200|SUCCEEDED|0|100, 4950, 0, 99|0.613|
|D パラメーター|200|SUCCEEDED|0|10, 45|0.540|
|E 構文エラー|200|FAILED|0|取得不可|0.309|
|F 空の結果|200|SUCCEEDED|0|0行|0.405|

E では応答内のエラーコードが `BAD_REQUEST`、メッセージ内のエラークラスが `PARSE_SYNTAX_ERROR`、SQLSTATE が `42601` でした。ほかの5件ではエラーはありません。C は5秒以内に完了し、時間超過後の続行は未確認です。RUNNING は観測しませんでした。少数回の測定から速度差や料金は判断できません。

## 同じ構文エラーを待機0秒で送ったら

E の `SELEC 1` に `wait_timeout="0s"` を指定すると、POST は HTTP 200 の PENDING でした。GET 1回で FAILED になり、同じエラークラスと SQLSTATE を確認しました（1.510秒）。非同期では構文の誤りも後から判明します。

F と同じ空の入力を次の SQL で集計すると、既定の待機で POST が HTTP 200 の SUCCEEDED、GET 0回、0.615秒でした。

```sql
SELECT COUNT(*), SUM(id) FROM range(100) WHERE id < 0
```

結果は1行で、件数は0、合計は NULL です。GROUP BY のないこの集計では、返却行数から入力の有無は判断できません。

## Python で実行と結果取得をまとめる

Python 3.10 以降で、信頼できるワークスペースの HTTPS オリジンを DATABRICKS_HOST、既存の認証情報を DATABRICKS_API_TOKEN、対象 Warehouse の ID を DATABRICKS_WAREHOUSE_ID に設定した環境を使います。認証値をコードや出力に含めないでください。検証では稼働中の Warehouse を選んで ID を環境変数に渡しました。

```python
"""Python 3.10+。自分のワークスペースに対してのみ使用。"""

import json
import os
import re
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def request(method, path, data, timeout):
    host = os.environ["DATABRICKS_HOST"].rstrip("/")
    target = urlsplit(host)
    if (
        target.scheme != "https"
        or not target.hostname
        or target.username
        or target.path
        or target.query
        or target.fragment
    ):
        raise ValueError("HTTPSのワークスペースのオリジンを指定してください")
    req = Request(
        host + "/api/2.0/sql/statements" + path,
        method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["DATABRICKS_API_TOKEN"],
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=timeout) as res:
            raw = res.read()
            if not raw and path.endswith("/cancel"):
                return res.status, {}
            return res.status, json.loads(raw)
    except HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}") from None
    except (URLError, ValueError) as e:
        raise RuntimeError("通信または応答形式のエラー") from None


def execute(sql, warehouse, options=None, budget=60):
    start = time.monotonic()
    deadline = start + budget
    states = []
    path = ""
    delay = 1
    payload = dict(
        options or {},
        statement=sql,
        warehouse_id=warehouse,
        disposition="INLINE",
        format="JSON_ARRAY",
    )
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("待機上限")
            code, r = request(
                "GET" if path else "POST", path, None if path else payload, left
            )
            if not path:
                first = code
                path = "/" + r["statement_id"]
            status = r["status"]
            state = status["state"]
            states.append(state)
            if state in ("SUCCEEDED", "FAILED", "CANCELED", "CLOSED"):
                break
            if state not in ("PENDING", "RUNNING"):
                raise RuntimeError("未知の状態")
            if time.monotonic() + delay >= deadline:
                raise TimeoutError("次の取得前に待機上限")
            time.sleep(delay)
            delay = min(delay * 2, 5)
    except Exception as original:
        if path and states and states[-1] in ("PENDING", "RUNNING"):
            try:
                request("POST", path + "/cancel", {}, 5)
            except Exception as cancel_error:
                raise original from cancel_error
        raise
    error = status.get("error", {})
    msg = error.get("message", "")
    cls = re.search(r"\[([A-Z_.0-9]+)\]", msg)
    sqlstate = re.search(r"SQLSTATE:?\s*([A-Z0-9]{5})", msg)
    rows = None
    if state == "SUCCEEDED":
        m = r["manifest"]
        rows = r.get("result", {}).get("data_array") or []
        if (
            m.get("truncated")
            or m["total_row_count"] != len(rows)
            or m.get("total_chunk_count", 0) > 1
        ):
            raise ValueError("結果が不完全です。小規模な単一チャンク専用です")
    return dict(
        http=first,
        states=states,
        polls=len(states) - 1,
        final=state,
        rows=rows,
        elapsed_s=round(time.monotonic() - start, 3),
        error_class=cls[1] if cls else None,
        sqlstate=sqlstate[1] if sqlstate else None,
        api_error=error.get("error_code"),
    )


aggregate = "SELECT COUNT(*) AS row_count, SUM(id) AS total, MIN(id) AS min_id, MAX(id) AS max_id FROM range(100)"
cases = {
    "a_default": (aggregate, {}),
    "b_async": (aggregate, {"wait_timeout": "0s"}),
    "c_continue": (aggregate, {"wait_timeout": "5s", "on_wait_timeout": "CONTINUE"}),
    "d_parameter": (
        "SELECT COUNT(*) AS cnt, SUM(id) AS total FROM range(100) WHERE id < :limit_value",
        {"parameters": [{"name": "limit_value", "type": "INT", "value": "10"}]},
    ),
    "e_invalid": ("SELEC 1", {}),
    "f_empty": ("SELECT id FROM range(100) WHERE id < 0", {}),
}
if __name__ == "__main__":
    warehouse = os.environ["DATABRICKS_WAREHOUSE_ID"]
    for test_name, (sql, options) in cases.items():
        print(
            json.dumps(dict(test_name=test_name, **execute(sql, warehouse, options))),
            flush=True,
        )
```

この関数は小さな集計に絞っています。JSON_ARRAY では数値も文字列として返るので、集計を続けるなら型を確認して変換します。成功時に取得行数を照合し、切り詰めや複数チャンクはエラーにします。INLINE は25 MiBまでです。大きな結果には別途チャンク取得や外部リンクの扱いが必要です。

呼び出し側では `final` を確認します。FAILED、CANCELED、CLOSED の `rows` は Python の `None`、成功して0件なら `[]` です。通信や HTTP エラーは例外として扱います。エラークラスの抽出は今回のメッセージ形式に依存します。

GET の前に1秒、2秒、4秒、以後5秒ずつ待ちます。60秒の予算から残りを計算しますが、通信のタイムアウトは各ソケット操作にかかるため、全処理が必ず60秒以内に終了する保証はありません。次の待機を確保できない場合など、最後の確認状態が PENDING または RUNNING のときに例外が起きたら、自分の実行 ID に限って[キャンセル](https://docs.databricks.com/api/workspace/statementexecution/cancelexecution)を要求します。この通信は別枠です。要求が失敗した場合も元の例外を残します。

手動中断や未知の状態ではキャンセルを要求しません。

この例は GET が一度でも HTTP 429 や 5xx で失敗すると、再試行せずにキャンセルを要求します。ID は関数の中だけで使い、例外や戻り値には含めません。長い処理に応用するなら、権限を制限した場所で ID を管理し、一時的なエラーでは期限内に同じ ID で GET を再試行します。キャンセルの受付だけでは取り消しの完了は分からないので、最後の状態を GET で確かめてください。掲載コードにはこの追跡処理はありません。

実機では最大1回の GET で完了しました。2回目以降の GET、待機間隔の延長、待機予算の不足、切り詰め、複数チャンク、キャンセルの分岐は模擬応答での確認に限ります。停止中の Warehouse の起動や60秒経過は試していません。

## まとめ

POST を受け付けたら、まず SQL の状態を見ます。待機中なら同じ ID を GET し、成功時は行数まで確かめることで、SQL の失敗と結果が0行の成功を区別できます。

POST の応答を失い ID が不明な場合、この関数は追跡もキャンセルもできません。更新系 SQL は再送前に実行履歴と反映状況を照合してください。今回の対象は読み取りだけです。キャンセル要求と完了確認、長時間の非アクティブによる失敗は実機では試していません。

## 参考資料

2026年12月31日 JST に次の公開ページで HTTP 200 と本文を確認しました。
- [KBの非アクティブ事例](https://kb.databricks.com/dbsql/query-timeout-due-to-inactivity-error-when-using-the-sql-execution-api)　2025年2月7日最終公開。PENDINGで連絡を絶つ問題に対し、同じIDをGETする手順を紹介。
- [AWSチュートリアル](https://docs.databricks.com/aws/en/dev-tools/sql-execution-tutorial)　2026年12月28日更新。Databricks SQL利用資格とWarehouseのCAN USE、0秒と5〜50秒の待機を説明。
- [Execute](https://docs.databricks.com/api/workspace/statementexecution/executestatement)　既定は10秒と CONTINUE、INLINE 25 MiB上限、名前付きパラメーター、0sならIDとPENDINGを返す。
- [Get](https://docs.databricks.com/api/workspace/statementexecution/getstatement)　PENDING、RUNNINGの後にSUCCEEDED、FAILED、CANCELED、CLOSEDを区別。CLOSEDは成功後で結果取得不可。SQL失敗でも200を返す場合あり。
- [Cancel](https://docs.databricks.com/api/workspace/statementexecution/cancelexecution)　対象IDのキャンセル要求。API参照ページの個別更新日は不明。

#Databricks #SQL #Python #RESTAPI #データエンジニアリング
