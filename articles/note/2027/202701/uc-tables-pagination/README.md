# Unity Catalog のテーブル一覧を REST API と Python SDK で取得すると、max_results=2 で何件返るか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks の Unity Catalog でテーブル一覧をページに分けて取得する機能の検証記事です。

[REST API の List tables](https://docs.databricks.com/api/uc-tables/v1/list-tables)

[Databricks SDK for Python の TablesAPI.list](https://databricks-sdk-py.readthedocs.io/en/latest/workspace/catalog/tables.html)

## この記事の全体像

5つのテーブルを作った利用者が、テーブルや権限を変更せずに一覧を取得しました。`max_results=2` で REST API を1回呼ぶと2件返りました。次のページを最後までたどると5件、Python SDK のイテレーターを最後まで読むと同じ5件を取得できました。

![5つのテーブルを作った利用者が、テーブルや権限を変更せずに一覧を取得しました。max_results=2 で REST API を1回呼ぶと2件返りました。次のページを最後までたどると5件、Python SDK のイテレーターを最後まで読むと同じ5件を取得できました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/uc-tables-pagination/images/01-overview.png)

## 5件のうち、最初の2件だけで終えてよいか

棚卸し用の一覧を作るとき、最初の応答だけを保存すると、今回は3件が漏れます。終了の判断には **次のページを取得するための next_page_token があるか** を使います。値があれば、同じ条件のまま次のリクエストの `page_token` に渡します。

今回は取得中にテーブルや権限を変更せず、`next_page_token` がなくなった時点で、実行者に見える範囲の取得が完了したと判断しました。同じ利用者の SQL と照合しても、双方から見えないテーブルの欠落は検出できません。

一般の利用者なら、テーブルの所有権または `SELECT` に加え、親のカタログとスキーマの所有権またはそれぞれの `USE CATALOG` と `USE SCHEMA` を確認します。

公式仕様では、順序に保証はなく、0件のページにも次がある場合があります。`max_results` の推奨値は 0 です。ページの大きさをサーバーに任せる指定で、正の値なら指定値とサーバー設定の小さい方が上限になります。指定できる最大値は 50 です。50 と 51 は実測していません。

## SHOW TABLES と取得結果を照合する

2027年1月2日に AWS の Databricks で、Serverless SQL Warehouse（2026.49）と Databricks SDK for Python 0.180.0 を使いました。[SDK の公式資料](https://docs.databricks.com/aws/en/dev-tools/sdk-python)では Beta と案内されています。

同じ利用者が専用スキーマに Delta テーブルを5つ作り、各テーブルに1行ずつ入れました。[SHOW TABLES](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-aux-show-tables) で確認した名前は `t01, t02, t03, t04, t05` です。集合に変換すると同じテーブルの二重取得を見落とすため、この5件を基準に、取得した名前を重複を残したまま並べ替えて比較しました。

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/uc-tables-pagination/images/02-table.png)

単発で別に取得した2件は `t01, t02` でした。全ページを取得した6通りはいずれも対照と名前が一致し、重複は0件でした。SDK 内部のリクエスト回数は計測していません。

## 再現用の Python コード

ローカルに `pip install databricks-sdk==0.180.0 requests` で導入し、環境変数 `DATABRICKS_HOST` と `DATABRICKS_TOKEN` に対象ワークスペースの URL と有効な PAT を設定します。Serverless SQL Warehouse が1台で利用権限があり、[カタログを作成できる](https://docs.databricks.com/aws/en/catalogs/create-catalog)検証環境を使います。管理ストレージの既定の保存先が設定済みで、配下にスキーマとテーブルを作成できることも前提です。

**専用カタログを作成し、最後に配下ごと削除します。** 他の処理が使わない名前に変更し、並列実行は避けてください。掲載用に名前と認証変数を変更し、作成前の削除処理を省いています。掲載版も新規カタログで再実行し、6通りの一致と削除後の該当カタログ0件を確認しました。物理データの消去は確認していません。

```python
import os
from importlib.metadata import version
from time import sleep

import requests
from databricks.sdk import WorkspaceClient

host = os.environ["DATABRICKS_HOST"].rstrip("/")
access = os.environ["DATABRICKS_TOKEN"]
w = WorkspaceClient(host=host, token=access, auth_type="pat")
http = requests.Session()
http.headers["Authorization"] = f"Bearer {access}"
catalog = "demo_uc_pages_05"
schema = "sample"
scope = dict(catalog_name=catalog, schema_name=schema)
url = host + "/api/2.1/unity-catalog/tables"


def sql(statement):
    api = w.statement_execution
    r = api.execute_statement(statement, warehouse, wait_timeout="30s")
    while r.status.state.value in ("PENDING", "RUNNING"):
        sleep(1)
        r = api.get_statement(r.statement_id)
    if r.status.state.value != "SUCCEEDED":
        raise RuntimeError(r.status.error.error_code)
    return r.result.data_array or []


def scan(limit, once=False):
    params = dict(scope, max_results=limit)
    names = []
    while True:
        response = http.get(url, params=params, timeout=30)
        page = response.json()
        if not response.ok:
            print(limit, response.status_code, page.get("error_code"))
            return
        batch = [t["name"] for t in page.get("tables", [])]
        names.extend(batch)
        print(
            limit, response.status_code, len(batch), bool(page.get("next_page_token"))
        )
        if once or not page.get("next_page_token"):
            return names
        params["page_token"] = page["next_page_token"]


def run():
    global warehouse
    warehouse = next(x.id for x in w.warehouses.list() if x.enable_serverless_compute)
    print(version("databricks-sdk"), sql("SELECT current_version().dbsql_version"))
    exists = f"SHOW CATALOGS LIKE '{catalog}'"
    if sql(exists):
        raise RuntimeError("occupied")
    sql(f"CREATE CATALOG {catalog}")
    try:
        prefix = f"{catalog}.{schema}"
        sql(f"CREATE SCHEMA {prefix}")
        for i in range(1, 6):
            sql(f"CREATE TABLE {prefix}.t{i:02} USING DELTA AS SELECT {i} AS id")
        print("show", sorted(r[1] for r in sql(f"SHOW TABLES IN {prefix}")))
        print("once", sorted(scan(2, once=True)))
        for limit in [0, 1, 2]:
            print("all", limit, sorted(scan(limit)))
            print(
                "sdk",
                limit,
                sorted(t.name for t in w.tables.list(**scope, max_results=limit)),
            )
        print("negative", scan(-1))
    finally:
        sql(f"DROP CATALOG {catalog} CASCADE")
        print("remaining", len(sql(exists)))


if __name__ == "__main__":
    run()
```

`scan` の出力は指定値、HTTP ステータス、ページの件数、次ページの有無です。2件ずつ取得したときの実測は次のとおりでした。

```text
2 200 2 True
2 200 2 True
2 200 1 False
```

## 空のページで終了すると何が起きるか

今回の実機では、次がある空ページは出ませんでした。別途、Python の `unittest.mock.patch` で `http.get` を差し替え、次のトークン付きの空ページに続いて `t05` を1件返すと、`scan(2)` は2回目まで進み、`t05` を取得しました。ここで0件を終了条件にすると、2回目の呼び出しに進めず、この1件を取りこぼすと考えられます。0件で終了する実装は試していません。

先ほどのコードを `reproduce.py` として保存し、同じディレクトリで次を実行します。最後の行の結果は `True` で、2回目のリクエストに模擬トークンが渡っていました。

```python
from unittest.mock import Mock, patch
from reproduce import http, scan

# 通信部分だけを、空ページと次の1件に置き換える。
with patch.object(http, "get") as get:
    first = Mock(status_code=200, ok=True)
    first.json.return_value = {"tables": [], "next_page_token": "dummy"}
    last = Mock(status_code=200, ok=True)
    last.json.return_value = {"tables": [{"name": "t05"}]}
    get.side_effect = [first, last]
    print(scan(2), get.call_count)
    print(get.call_args.kwargs["params"].get("page_token") == "dummy")
```

一覧に含まれる範囲は権限に依存します。今回はテーブルを作った利用者の権限で照合し、途中の追加や削除、権限変更は試していません。今回の3ページという結果を処理に組み込まず、REST では`next_page_token` がなくなるまで、SDK ではイテレーターが尽きるまで読みます。取得中にテーブルや権限が変わった場合に全件を取得できるかは未確認です。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/uc-tables-pagination/README.md)

#Databricks #UnityCatalog #Python #RESTAPI #データエンジニアリング
