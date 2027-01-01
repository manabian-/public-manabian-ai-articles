# Azure Databricks Sandbox 検証シリーズ（全5回・第1回）　コマンドを続けて実行すると、変数とファイルは残るか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Azure Databricks Sandbox で Python とシェルを実行し、次のコマンドに何が引き継がれるかを検証しました。

[Azure Databricks Sandbox](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox)

## この記事の全体像

同じ稼働中の Sandbox で `execute_command_sync` を別々に呼びました。前のシェルで export した環境変数は次のシェルから見えず、Python の変数も次の Python から参照できませんでした。どちらも /tmp に書いたファイルは読めました。一方、同じ呼び出しでシェルが起動した子プロセスには環境変数が渡りました。

作成前に ID を控えてください。応答を受け取れない場合は、照会名 `sandboxes/<ID>` で対象を探し、状態と所有者を確認します。付属の safe.py は作成時の返却名と ID が一致した場合に、終了時にその環境の削除を試みる補助例です。Azure 上では未実行です。処理後に残存の有無を確認してください。実行ログには掲載例で省いたラベルや PID も含まれます。

![別々の SDK 呼び出しで変数が未定義になり、ファイルは読めた結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/01-overview.png)

検証環境は Azure Databricks の Japan East、Premium です。2027年1月1日（UTC）に Databricks SDK for Python 0.180.0 を使いました。

実行結果の画像は、保存したログや転記した出力を端末に再表示して撮影しました。画像の左端は検証ログの行番号です。初回と追試は別に採番しています。時刻や識別子、パスは一部省略・置換しています。コードは読みやすく整理した抜粋で、掲載した形での一括実行はしていません。

## Sandbox を作成し、起動を確かめる

Databricks Sandbox は、Python やシェルのコードを隔離されたサーバーレス環境で実行できる機能です。今回はノートブックのセルを続けて実行する感覚で値を渡せるか、Python SDK から試しました。

検証時点では Beta です。対応リージョンとワークスペースのプレビュー設定を確認し、認証済みの環境から作成します。起動中は課金対象です。

```python
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sandbox import Sandbox, SandboxSpec
from databricks.sdk.service.sandbox import SandboxState
from time import monotonic, sleep
from uuid import uuid4

api = WorkspaceClient().sandbox
sandbox_id = "example-" + uuid4().hex[:16]
print(sandbox_id, flush=True)
box = api.create_sandbox(
    Sandbox(spec=SandboxSpec()),
    sandbox_id=sandbox_id,
)
print("create", box.status.state.value)
deadline = monotonic() + 300
while monotonic() < deadline:
    state = api.get_sandbox(box.name).status.state
    print("get", state.value)
    if state == SandboxState.SANDBOX_STATE_RUNNING:
        break
    if state == SandboxState.SANDBOX_STATE_STOPPED:
        raise RuntimeError(box.name)
    sleep(3)
else:
    raise TimeoutError(box.name)
```

![追試で作成直後と初回照会は PENDING、次の照会で RUNNING](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/02-wait.png)

追試では、作成直後と最初の照会は PENDING でした。3秒間隔、上限5分は今回の設定です。時間切れでも作成処理が続く可能性があるため、処理を中断した場合は `box.name` で状態を調べ、不要な環境を削除します。

初回の検証では一覧にも同じ ID があることを確認しました。末尾の True が照合結果です。

![保存済み実行ログの抜粋。取得した状態が RUNNING で、一覧にも同じ ID がありました。末尾の True は一覧との照合結果です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/03-log.png)

## COMPLETED でも終了コードは 7

終了コードはコマンドが終了時に返す数値です。通常、0 は成功、0 以外は失敗を表します。

次の2つを別々に実行しました。2つ目は、標準出力と標準エラーに文字列を書いてから、意図的に終了コード 7 を返します。

```python
def run(command):
    return api.execute_command_sync(
        box.name, "/bin/bash", args=["-c", command]
    )

ok = run("""pwd; whoami; python3 -V; python3 -c "print(2+3)" """)
print(ok.status, ok.exit_code, ok.stdout)
ng = run("echo ok; echo test >&2; exit 7")
print(ng.status, ng.exit_code, ng.stdout, ng.stderr, ng.truncated)
```

![保存済み実行ログの抜粋。9行目は終了コード 0、10行目は 7 です。どちらも COMPLETED で、末尾の False は出力の切り詰めがなかったことを表します。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/04-log.png)

9行目は終了コード 0、10行目は 7 です。どちらも COMPLETED で、末尾の False は出力の切り詰めがなかったことを表します。

最初の処理では Python 3.12.3 が 5 を返しました。2つ目も標準出力には ok と表示されます。後続処理を進めるか判断するときは、**実行状態と終了コードの両方**を確認します。

## 変数とファイルを同時に書き込む

追試では、シェル内で A27 を export してから子の Python を起動し、続けて別の SDK 呼び出しでシェルを起動しました。`$$` はシェルのプロセス ID です。以下は新規作成した環境で各例を1回ずつ実行する前提です。並行実行する場合はファイル名を分けてください。

```python
print(run('export A27=yes; echo $$ "$A27"; echo H27 >/tmp/example-sh; python3 -c \'import os;print("child",os.getenv("A27"))\'').stdout)
print(run('echo $$ ${A27-unset}; cat /tmp/example-sh').stdout)

```

![同一呼び出しの子では yes、次のシェルでは unset と H27](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/05-child.png)

子の Python は yes を取得できました。次の SDK 呼び出しでは unset となり、ファイルからは H27 を読めました。親から子への環境変数の継承と、別の呼び出しへの引き継ぎは区別できます。

Python 自体の変数についても、別々に起動して確認しました。

```python
print(run('python3 -c \'x=27;print(x);open("/tmp/example-py","w").write("P27")\'').stdout)
print(run('python3 -c \'print(globals().get("x","unset"),open("/tmp/example-py").read())\'').stdout)
```

![追試で Python の変数は unset、ファイルは P27](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/06-python.png)

次は初回の結果です。

![保存済み実行ログの抜粋。シェルのプロセス ID は 563 から 564、Python は 565 から 566 に変わりました。どちらも変数は unset で、ファイルの内容は残りました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/07-log.png)

シェルのプロセス ID は 563 から 564、Python は 565 から 566 に変わりました。どちらも変数は unset で、ファイルの内容は残りました。14行目の P27 に続く2つの False は、それぞれ spark、dbutils が Python のグローバル変数に存在しなかったことを示します。

初回検証時には、標準イメージの2つの環境で書き込む値を変えて計3回追試しました。うち1つの環境は永続化を有効にしていました。直後の別プロセスからファイルを読める点は3回とも同じでした。ここで確認したのは稼働中の挙動です。停止を挟んだ結果は第4回で扱います。1つの処理を分割する場合、変数をそのまま使いたい部分は同じ Python プロセス内で実行するのが簡単です。

## 手元と Sandbox の間でファイルを往復させる

```python
from io import BytesIO

data = "検証用データ\n".encode()
path = "/tmp/example.txt"
api.upload_file(box.name, BytesIO(data), path)
print(run("cat " + path).stdout == data.decode())
print(api.download_file(box.name, path).contents.read() == data)
```

![保存済み実行ログの抜粋。内部で読み取った文字列と、ダウンロードしたバイト列の両方が元データと一致しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/08-log.png)

内部で読み取った文字列と、ダウンロードしたバイト列の両方が元データと一致しました。

## 標準環境でライブラリを追加する

新しい標準環境で追試すると、uv は /usr/local/bin/uv にあり、バージョンは 0.13.10 でした。python3 は pip モジュールを見つけられませんでした。

![uv のパスとバージョン、pip の終了コード 1](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/09-tools.png)

次の2行は Sandbox 内でそれぞれ別の呼び出しとして実行しました。

```bash
uv pip install --target /tmp/example-lib humanize==4.12.3
PYTHONPATH=/tmp/example-lib python3 -c 'import humanize; print(humanize.__version__)'
```

![追試でインストールと別呼び出しでの import に成功](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/10-uv.png)

初回にも同じバージョンを読み込めました。

![保存済み実行ログの抜粋。16〜17行目が導入と読み込みに失敗した時点の記録です。末尾に転記した uv コマンドの実行後、82〜83行目のとおり別の呼び出しで humanize 4.12.3 を読み込めました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/11-log.png)

16〜17行目が導入と読み込みに失敗した時点の記録です。末尾に転記した uv コマンドの実行後、82〜83行目のとおり別の呼び出しで humanize 4.12.3 を読み込めました。

## タイムアウト後に子プロセスを確認する

5秒待ってからファイルを作る処理では、両条件のコマンドが終了してから6秒待って照会しました。制限時間が1秒ならファイルはなく、10秒なら作成されました。では、シェルがバックグラウンドで起動した処理も止まったのでしょうか。

別の試験で sleep 60 をバックグラウンドで実行し、親のシェルで終了を待ちました。実行が1秒でタイムアウトした後に2秒待ち、起動時のプロセス ID を ps で検索しました。

```python
from google.protobuf.duration_pb2 import Duration
from time import sleep

result = api.execute_command_sync(
    box.name, "/bin/bash",
    args=["-c", "sleep 60 & echo $! >/tmp/example-pid; ps -p $! -o pid,comm; wait"],
    execution_timeout=Duration(seconds=1),
)
print(result.status, result.stdout)
sleep(2)
print(run('ps -p "$(cat /tmp/example-pid)" -o pid,comm,stat').stdout)
```

![保存済み実行ログの抜粋。タイムアウト後にも PID 1109 の sleep が S 状態で残っていました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/12-log.png)

タイムアウト後にも PID 1109 の sleep が S 状態で残っていました。

この1回の試験で確認したのは、照会した時点で子プロセスが残っていたことです。書き込み処理を再実行する前には、前の処理が続いていないかも確認したいところです。

検証後は対象の ID を照合して Sandbox を削除しました。次の削除処理はこの手順で作成した環境だけを対象にします。必要なファイルを退避し、例外時もこの後始末を行ってください。

```python
api.delete_sandbox(box.name)
print("deleted", not any(x.name == box.name for x in api.list_sandboxes()))
```

![追試で一覧から対象が消えたことを確認](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-01-commands/images/13-deleted.png)

次回は、毎回ライブラリを導入する手間を省くため、必要なライブラリを含むイメージを Artifact Registry に登録します。

## 参考資料

[Azure Databricks Sandbox](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox)

[Python SDK で Sandbox を管理する](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox-usage-guide)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/sandbox-01-commands/README.md)

#AzureDatabricks #Databricks #Sandbox #Python #サーバーレス
