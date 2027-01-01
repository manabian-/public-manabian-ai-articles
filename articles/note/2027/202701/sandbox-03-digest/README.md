# Azure Databricks Sandbox 検証シリーズ（全5回・第3回）　タグを付け替えるとどの版が起動するか。digest 指定と比較

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Azure Databricks Sandbox でカスタムイメージを指定し、タグの付け替え前後と digest 固定で起動する版を比較しました。

[カスタムイメージから Sandbox を作成する](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox-custom-image)

## この記事の全体像

同じ demo というタグを指定しても、新たに作った Sandbox では付け替え前に v1、付け替え後に v2 が起動しました。付け替えた後も、旧版の digest を指定すると v1 を起動できました。

作成前に起動対象が SUCCESS であることを確認し、条件ごとに異なる ID を控えます。付属の safe.py は作成時の返却名と ID が一致した場合に、終了時にその環境の削除を試みる補助例です。Azure 上では未実行です。処理後に残存の有無を確認してください。作成応答を受け取れない場合は記録した ID で状態と所有者を確認してください。

![同じ demo というタグを指定しても、新たに作った Sandbox では付け替え前に v1、付け替え後に v2 が起動しました。付け替えた後も、旧版の digest を指定すると v1 を起動できました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/01-overview.png)

タグの参照先が変わった後も、旧版の digest は同じ版を指しました。

検証環境は Azure Databricks の Japan East、Premium です。2027年1月1日（UTC）に Databricks SDK for Python 0.180.0 を使いました。Sandbox は検証時点で Beta です。ワークスペースでプレビューを有効にし、稼働中の課金に注意してください。

実行結果の画像は、保存したログや転記した出力を端末に再表示して撮影しました。画像の左端は検証ログの行番号です。初回と追試は別に採番しています。時刻や識別子、パスは一部省略・置換しています。コードは読みやすく整理した抜粋で、掲載した形での一括実行はしていません。

## 起動した版をどう見分けるか

第2回で登録した2版には、同じバージョンの DuckDB と Polars が入っています。どちらで計算しても答えは同じです。そこで、ビルド時に /opt/image-version.txt に書き込んだ文字列の末尾が v1 か v2 かで、起動した版を見分けました。第2回の MARK に別の値を指定した場合は、その値と照合してください。

タグは別の版に付け替えられる名前です。digest はイメージの内容から決まる識別子です。ここでは v1 の digest を D1、v2 を D2 と呼びます。ログの先頭8桁はそれぞれ 0d30376d と 4c86608b です。

## demo が v1 を指すとき

まず demo を D1 に付けました。その後、登録者の認証で2版の変換状態が SUCCESS であることを確認してから、起動を要求しました。image_uri には Registry のホスト名を含めず、カタログ名、スキーマ名、イメージ名の後ろにタグを付けます。起動する利用者には USE CATALOG、USE SCHEMA と READ VOLUME が必要です。次のコードは手元で実行します。タグ指定の試験が終わったら、作成した ID を確認して api.delete_sandbox(box.name) で削除します。image は実際の3階層名に置き換え、作成ごとに未使用の ID を使ってください。

```python
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sandbox import EnvironmentSpec, Sandbox, SandboxSpec

api = WorkspaceClient().sandbox
image = "catalog.schema.example"
spec = SandboxSpec(environment=EnvironmentSpec(image_uri=image + ":demo"))
box = api.create_sandbox(Sandbox(spec=spec), sandbox_id="example-tag-01")
```

第1回と同じように RUNNING まで待ちます。起動要求の直前と RUNNING の確認直後に、Registry の demo が指す digest を照合しました。次のコードは **Sandbox 内の Python** で実行します。

```python
from pathlib import Path
import duckdb
import polars as pl

print(Path("/opt/image-version.txt").read_text().strip())
print(duckdb.__version__, pl.__version__,
      duckdb.sql("SELECT sum(i) FROM range(1,4) t(i)").fetchone()[0],
      pl.Series([1, 2, 3]).sum())
```

![保存済み実行ログの抜粋。demo と v1 が同じ digest に並び、起動した環境でも v1 を確認しました。最後の 6 と 6 は2つのライブラリで求めた合計です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/02-log.png)

demo と v1 が同じ digest に並び、起動した環境でも v1 を確認しました。最後の 6 と 6 は2つのライブラリで求めた合計です。

## demo を v2 に付け替える

v2 のマニフェストを demo というタグで登録しました。Registry 上で demo と v2 が同じ D2 を指すことを確認してから、同じ image_uri と新しい Sandbox ID で起動しました。初回のログ148行でマニフェスト登録の 201 と D2 を確認できます。

![demo への PUT が成功し、demo と v2 が D2 を指した記録](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/03-move.png)

![保存済み実行ログの抜粋。新規作成した Sandbox の版識別用ファイルは v2 でした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/04-log.png)

新規作成した Sandbox の版識別用ファイルは v2 でした。画像02と03の demo の位置を比較すると、v1 側から v2 側に移っています。

## 旧版と新版をそれぞれ digest で指定する

同じ状態で、タグの代わりに @ と digest の全文を指定します。次の例では digest に sha256: から始まる値を渡します。

```python
def pinned_spec(image, digest):
    return SandboxSpec(
        environment=EnvironmentSpec(image_uri=f"{image}@{digest}")
    )
```

手元の SDK から次のように呼び出します。前の例で定義した api と image を使います。digest には Registry で確認した D1 または D2 の全文を渡します。チュートリアル中の D1 や8桁の値はそのままでは使えません。

```python
from uuid import uuid4
from shlex import quote
from time import monotonic, sleep
from databricks.sdk.service.sandbox import SandboxState

def wait_running(api, name):
    end = monotonic() + 300
    while monotonic() < end:
        state = api.get_sandbox(name).status.state
        if state == SandboxState.SANDBOX_STATE_RUNNING:
            return
        if state == SandboxState.SANDBOX_STATE_STOPPED:
            raise RuntimeError(name)
        sleep(3)
    raise TimeoutError(name)

def create_pinned(image, digest):
    sandbox_id = "example-" + uuid4().hex[:16]
    print(sandbox_id, flush=True)
    return api.create_sandbox(
        Sandbox(spec=pinned_spec(image, digest)),
        sandbox_id=sandbox_id,
    )

box = create_pinned(image, digest)
wait_running(api, box.name)
script = 'from pathlib import Path; print(Path("/opt/image-version.txt").read_text().strip())'
result = api.execute_command_sync(
    box.name, "/bin/bash", args=["-c", "python -c " + quote(script)]
)
print(result.status, result.exit_code, result.stdout)
```

終了時の削除処理は safe.py の temporary_box を参照してください。最初に D1 を指定しました。各試験後には対象 ID を照合して Sandbox を削除しました。

![保存済み実行ログの抜粋。demo は v2 を指したままですが、D1 から起動した環境のファイルには v1 と書かれていました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/05-log.png)

demo は v2 を指したままですが、D1 から起動した環境のファイルには v1 と書かれていました。

次に D2 を指定し、さらに別の Sandbox を作成しました。

![保存済み実行ログの抜粋。D2 から起動した環境では v2 が表示されました。4回とも合計は 6 でした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/06-log.png)

D2 から起動した環境では v2 が表示されました。4回とも合計は 6 でした。合計が同じなので、版の判定には使えません。

![比較テーブル　初回の新規作成（各1回）、demo の参照先、版印の末尾](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/07-table.png)

### 別のスキーマに再登録した版でも起動できるか

追試では、再登録した D1 と D2 をそれぞれ指定して新規作成し、起動後に版印の読み取りと集計を行いました。

![追試で D1 指定から v1 が起動し両方の合計が 6](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/08-d1.png)

![追試で D2 指定から v2 が起動し両方の合計が 6](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-03-digest/images/09-d2.png)

## 障害を再現するときに残しておく情報

タグの参照先を起動前後に照合しても、内部でタグを解決した瞬間の値までは分かりません。障害調査で同じ版を使いたい場合は、事前に digest 全文を取得してその値で起動し、指定した digest と Sandbox ID を記録します。Registry にその版を残し、入力データや実行設定も別に控えます。

初回の4件と追試の2件はすべて新規作成です。実行中の Sandbox や、タグで作成した環境を再起動したときの挙動は確認していません。次回は D2 に固定し、実行中に書いたファイルがどこまで残るかを調べます。

## 参考資料

[カスタムイメージから Sandbox を作成する](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox-custom-image)

[Artifact Registry の概要と制限](https://learn.microsoft.com/en-us/azure/databricks/artifact-registry/)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/sandbox-03-digest/README.md)

#AzureDatabricks #Databricks #Sandbox #Docker #ArtifactRegistry
