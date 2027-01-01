# Azure Databricks の Serverless ジョブで Spark を使わないと、DBU 消費量はどう変わる？

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Azure Databricks の Serverless Notebook ジョブで、集計コードから Spark API を呼び出す場合と呼び出さない場合の DBU 消費量を検証します。

[Azure Databricks 公式｜Serverless でのジョブ実行](https://learn.microsoft.com/en-us/azure/databricks/jobs/run-serverless-jobs)

[Azure Databricks 公式｜課金利用量のシステムテーブル](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/billing)

[Azure Databricks 公式｜Iceberg クライアントからのアクセス](https://learn.microsoft.com/en-us/azure/databricks/external-access/iceberg)

[DuckDB 公式｜Iceberg REST カタログ](https://duckdb.org/docs/2.0/core_extensions/iceberg/catalogs)

## この記事の全体像

小さな集計に Spark を使わなければ、Databricks のコストを抑えられるでしょうか。4つのジョブを各1回実行したところ、Spark SQL の DBU 消費量を100とすると、Spark API を呼ばなかった3本は1.28〜1.94でした。そのうち、同じ100万行の Iceberg テーブルを3回集計するジョブでは、Spark を使わない方法の一例として DuckDB を選びました。

![Spark SQL を100とした DuckDB の DBU 指数は1.94、所要時間指数は85.62](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e895f4c4b3ed99238817eab28702013fbddba06f/articles/note/2027/202701/serverless-duckdb-dbu/images/01-overview.png)

同じテーブルを読んだ2本に絞ると、Spark API を呼ばなかったジョブは所要時間が14.38%短く、DBU 消費量は98.06%少なくなりました。

## 100万行でも、読み取ったのは約1 MB

今回のテーブルは、0から999,999までの整数を格納した1列だけです。Spark SQL のクエリ履歴では、3回とも8ファイルから100万行、1,061,322バイトを読み取りました。結果キャッシュの利用は3回ともありません。DuckDB 側の物理読み取り量やキャッシュの状態は未計測です。

2027年1月1日に Azure の Japan East で、同じ課金 SKU の Serverless ジョブをすべて性能最適化モード（`PERFORMANCE_OPTIMIZED`）で実行しました。DuckDB は 2.0.1、スレッド数は2です。対話型 Notebook は今回の対象外です。

![A Python、B DuckDB、C DuckDB と Unity Catalog、D Spark SQL の相対比較](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/e895f4c4b3ed99238817eab28702013fbddba06f/articles/note/2027/202701/serverless-duckdb-dbu/images/02-index.png)

A・B はメモリ上で数列を作る参考例です。**同じテーブルを読む比較は C（DuckDB）と D（Spark SQL）** です。4つのジョブとも、3回の集計結果はすべて `499999500000` でした。

DBU（Databricks Unit）は Databricks の使用量を表す単位です。指数は「対象ジョブの使用量 ÷ D の使用量 × 100」で求めました。時間も同様に D を基準にしています。テーブル準備、後片付け、利用量の集計は別のジョブで行い、比較から外しました。

## 初回の14秒をどう読むか

D では、最初の `spark.sql(...).collect()` が約14.26秒、2回目と3回目はどちらも約0.86秒でした。初回のクエリ履歴に記録された時間は約3.10秒です。呼び出し時間との差は約11.16秒あります。

一方、C の初回は約0.46秒です。この時点でライブラリの導入とカタログへの接続は済んでいます。これらの準備を含め、最初の Python セルから3回目の集計終了までを測ると、C は約14.49秒、D は約16.44秒でした。

約11.16秒の差には、Spark の初回利用時に計算リソースを割り当てる時間が含まれているのかもしれません。ただし、履歴に表れない時間には、セッション初期化や通信、結果の受け取りも含まれ得ます。今回の記録からは、クラスターがいつ起動したかも、どの処理で DBU の差が生じたかも分かりません。

## 再現の手順

以下は実行したコードを、別の環境で試せるように整えた例です。接続先の確認方法と集計 SQL を変更しており、掲載版での再実行はしていません。実行には料金がかかります。

### 1. 検証専用のテーブルを用意する

Unity Catalog で外部データアクセスを有効にした検証環境を使います。カタログ作成と権限付与ができ、マネージドストレージを利用できることが前提です。全ジョブを同じ実行ユーザーで動かします。

以降の全コードの `demo_dbu_compare` を同じ未使用の名前に置き換えてください。既存のカタログと名前が重複した場合は、以降の処理を止めてください。

```python
# このカタログは今回の比較専用。既存オブジェクトの再利用は行わない。
user = spark.sql("SELECT current_user()").first()[0].replace("`", "``")
spark.sql("CREATE CATALOG demo_dbu_compare")
spark.sql("CREATE SCHEMA demo_dbu_compare.bench")
spark.sql(
    "CREATE TABLE demo_dbu_compare.bench.probe USING ICEBERG AS SELECT id FROM range(1000000)"
)
spark.sql(
    f"GRANT EXTERNAL USE SCHEMA ON CATALOG demo_dbu_compare TO `{user}`"
)
dbutils.notebook.exit("prepared")
```

先行検証では、外部アクセスが有効でも、権限付与前の DuckDB はストレージの認証で失敗しました。専用カタログで実行ユーザーに `EXTERNAL USE SCHEMA` を付与すると、一時認証情報が返り、テーブルを読めました。

### 2. 4本の Notebook に同じ開始セルを置く

A〜D を別々の Python Notebook にし、それぞれの先頭に次のセルを置きます。4本を1つのジョブにまとめると、今回の方法ではジョブごとの使用量を分けられません。

```python
from time import perf_counter, time_ns

started = time_ns()
t0 = perf_counter()
import json
import os

first_ms = (perf_counter() - t0) * 1000
print("first cell", started, first_ms)
```

### A. Python で数列を合計する

次のセルで整数の合計を3回計算します。`ms` は各回のミリ秒、`elapsed_ms` は開始セルからの経過時間です。

```python
result = {
    "start_ns": started,
    "pid": os.getpid(),
    "first_python_ms": first_ms,
}
times = []
values = []
for i in range(3):
    begin = perf_counter()
    value = sum(range(1000000))
    times.append(round((perf_counter() - begin) * 1000, 3))
    values.append(int(value))
result.update(
    ms=times, values=values, elapsed_ms=round((perf_counter() - t0) * 1000, 3)
)
assert values == [499999500000] * 3
dbutils.notebook.exit(json.dumps(result))
```

### B. DuckDB で数列を合計する

B と C では、共通の開始セルの次に以下を独立したセルとして置きます。

```python
%pip install duckdb==2.0.1
```

B は DuckDB 内で数列を生成します。

```python
import duckdb

con = duckdb.connect(config={"threads": 2})
result = {
    "start_ns": started,
    "pid": os.getpid(),
    "first_python_ms": first_ms,
}
times = []
values = []
for i in range(3):
    begin = perf_counter()
    value = con.execute(
        "SELECT sum(id) FROM range(1000000) t(id)"
    ).fetchone()[0]
    times.append(round((perf_counter() - begin) * 1000, 3))
    values.append(int(value))
result.update(
    ms=times, values=values, elapsed_ms=round((perf_counter() - t0) * 1000, 3)
)
assert values == [499999500000] * 3
con.close()
dbutils.notebook.exit(json.dumps(result))
```

### C. DuckDB で Unity Catalog のテーブルを読む

C では、開始セルと `%pip` の後に以下を実行します。Databricks SDK から取得した認証情報はメモリ上の一時シークレットに渡します。トークンや認証用 SQL は出力しないでください。

```python
import duckdb
import re
import certifi
import tempfile
from databricks.sdk import WorkspaceClient


def attach(con, catalog):
    client = WorkspaceClient()
    host = client.config.host.rstrip("/")
    if not re.fullmatch(
        r"https://adb-[0-9]+[.][0-9]+[.]azuredatabricks[.]net", host
    ):
        raise ValueError("Unexpected workspace")
    header = client.config.authenticate()["Authorization"]
    if not header.startswith("Bearer "):
        raise ValueError("Bearer required")
    try:
        con.execute(
            "CREATE TEMPORARY SECRET uc_token (TYPE iceberg, TOKEN '"
            + header[7:].replace("'", "''")
            + "')"
        )
    except Exception:
        raise RuntimeError("Secret creation failed") from None
    endpoint = host + "/api/2.1/unity-catalog/iceberg-rest"
    con.execute(
        f"ATTACH '{catalog}' AS uc (TYPE iceberg, SECRET uc_token, URI '{endpoint}', ACCESS_DELEGATION_MODE 'vended_credentials', READ_ONLY)"
    )
```

接続は読み取り専用です。Iceberg 拡張から Unity Catalog に一時認証情報を要求し、Azure 拡張でストレージにアクセスします。次のコードは C の関数定義に続けて、同じセルに貼り付けてください。

```python
folder = tempfile.TemporaryDirectory()
os.environ["SSL_CERT_FILE"] = certifi.where()
con = duckdb.connect(
    config={"extension_directory": folder.name, "threads": 2}
)
for ext in ("httpfs", "azure", "iceberg"):
    con.execute("INSTALL " + ext)
    con.execute("LOAD " + ext)
con.execute("SET azure_transport_option_type='curl'")
attach(con, "demo_dbu_compare")
result = {
    "start_ns": started,
    "pid": os.getpid(),
    "first_python_ms": first_ms,
}
times = []
values = []
for i in range(3):
    begin = perf_counter()
    value = con.execute("SELECT sum(id) FROM uc.bench.probe").fetchone()[0]
    times.append(round((perf_counter() - begin) * 1000, 3))
    values.append(int(value))
result.update(
    ms=times, values=values, elapsed_ms=round((perf_counter() - t0) * 1000, 3)
)
assert values == [499999500000] * 3
con.close()
folder.cleanup()
dbutils.notebook.exit(json.dumps(result))
```

### D. Spark SQL で同じテーブルを読む

D は開始セルの直後に次のセルを置きます。`collect()` で合計値を受け取るまでを計測します。

```python
result = {
    "start_ns": started,
    "pid": os.getpid(),
    "first_python_ms": first_ms,
}
times = []
values = []
for i in range(3):
    begin = perf_counter()
    value = spark.sql(
        "SELECT sum(id) FROM demo_dbu_compare.bench.probe"
    ).collect()[0][0]
    times.append(round((perf_counter() - begin) * 1000, 3))
    values.append(int(value))
result.update(
    ms=times, values=values, elapsed_ms=round((perf_counter() - t0) * 1000, 3)
)
assert values == [499999500000] * 3
dbutils.notebook.exit(json.dumps(result))
```

### 3. 1本ずつ実行して ID を記録する

Lakeflow Jobs で、Notebook タスクを1つだけ持つジョブを4つ用意します。コンピュートには Serverless を選び、性能最適化モードで A、B、C、D の順に各1回実行します。今回の測定では再試行を無効にしました。

各ジョブの Job ID、ジョブ全体の Run ID、タスクの Run ID を控えます。ジョブ全体の所要時間は、Jobs API の `end_time` と `start_time` の差です。次のコードは測定用とは別の Notebook で実行します。最初のセルでウィジェットを作り、ジョブ全体の Run ID を入力してから次のセルを実行してください。

```python
from databricks.sdk import WorkspaceClient

dbutils.widgets.text("job_run_id", "")
```

```python
client = WorkspaceClient()
run_id = int(dbutils.widgets.get("job_run_id"))
run = client.jobs.get_run(run_id=run_id)
print(run.job_id, run.run_id, run.tasks[0].run_id)
print((run.end_time - run.start_time) / 1000, "秒")
```

### 4. 検証用の権限とデータを片付ける

4本の終了後、準備で新規作成したカタログだけを対象に、別の Notebook で実行します。

```python
user = spark.sql("SELECT current_user()").first()[0].replace("`", "``")
spark.sql(
    f"REVOKE EXTERNAL USE SCHEMA ON CATALOG demo_dbu_compare FROM `{user}`"
)
spark.sql("DROP TABLE IF EXISTS demo_dbu_compare.bench.probe")
spark.sql("DROP SCHEMA IF EXISTS demo_dbu_compare.bench RESTRICT")
spark.sql("DROP SCHEMA IF EXISTS demo_dbu_compare.default RESTRICT")
spark.sql("DROP CATALOG demo_dbu_compare RESTRICT")
dbutils.notebook.exit(
    str(spark.sql("SHOW CATALOGS LIKE 'demo_dbu_compare'").count())
)
```

### 5. DBU を Spark SQL 基準の指数に変換する

`system.billing.usage` を参照できるユーザーで、SQL エディターから次の SQL を実行します。`:workspace_id` にはワークスペース ID を、`:job_a`、`:run_a`、`:task_a` には A の3種類の ID を文字列で指定します。B〜D も同様です。

```sql
-- SQL エディターで各パラメーターに実際の ID を文字列で指定する
WITH runs AS (
  SELECT * FROM VALUES
    ('A', :job_a, :run_a, :task_a),
    ('B', :job_b, :run_b, :task_b),
    ('C', :job_c, :run_c, :task_c),
    ('D', :job_d, :run_d, :task_d)
  AS r(pattern, job_id, run_id, task_id)
),
totals AS (
  SELECT r.pattern,
         count(u.record_id) AS records,
         collect_set(u.sku_name) AS skus,
         sum(u.usage_quantity) AS units
  FROM runs AS r
  LEFT JOIN system.billing.usage AS u
    ON u.workspace_id = :workspace_id
   AND u.usage_unit = 'DBU'
   AND u.usage_metadata.job_id = r.job_id
   AND u.usage_metadata.job_run_id IN (r.run_id, r.task_id)
  GROUP BY r.pattern
),
baseline AS (
  SELECT *, max(CASE WHEN pattern = 'D' THEN units END)
            OVER () AS spark_units
  FROM totals
)
SELECT pattern, records, skus,
       round(100 * try_divide(units, spark_units), 2) AS dbu_index,
       round(100 * (1 - try_divide(units, spark_units)), 2) AS reduction_pct
FROM baseline
ORDER BY pattern;
```

まず、全行で `records` が1以上あり、`skus` が同一かを確認します。基準の D が100、C が1.94なら、C の使用量は D より98.06%少ない計算です。

今回は実行の約7時間後に集計しました。利用記録は反映まで最大24時間かかる場合があります。未反映の行はゼロと見なさず、時間を置いて再照会してください。訂正に伴う負の値も合計に含めています。後日の訂正は未確認です。

## Spark を使わない構成を試すなら

小さな集計だけを実行する独立したジョブなら、Spark API を呼ばずに処理を完結させることで、コンピュートのコストを抑えられる可能性があります。今回の検証では、数列の合計には Python の組み込み関数も使い、Unity Catalog のテーブルを読む例には DuckDB を使いました。すでに Spark を使っているジョブの一部を置き換えた場合にも同じ差が出るかは分かりません。

今回の3回は同じジョブ内の繰り返しです。採用を判断するなら、実際のデータで C と D の実行順を入れ替えながらジョブを複数回実行し、所要時間と DBU のばらつきを比較します。外部アクセスを許可できる範囲や、ライブラリの管理にかかる費用も判断材料になります。

## 参考資料

[Azure Databricks 公式｜Serverless でのジョブ実行](https://learn.microsoft.com/en-us/azure/databricks/jobs/run-serverless-jobs)

[Azure Databricks 公式｜課金利用量のシステムテーブル](https://learn.microsoft.com/en-us/azure/databricks/admin/system-tables/billing)

[Azure Databricks 公式｜Iceberg クライアントからのアクセス](https://learn.microsoft.com/en-us/azure/databricks/external-access/iceberg)

[DuckDB 公式｜Iceberg REST カタログ](https://duckdb.org/docs/2.0/core_extensions/iceberg/catalogs)

[Azure Databricks 公式｜Serverless の課金データの反映時間](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/)

#Databricks #DuckDB #ApacheSpark #UnityCatalog #Azure
