# Azure Databricks Sandbox 検証シリーズ（全5回・第2回）　Artifact Registry への登録から Image Acceleration の成功を確認するまで

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Azure Databricks の Artifact Registry に2つのコンテナーイメージを登録し、Sandbox 向けの変換処理（Image Acceleration）の状態を調べました。

[Artifact Registry の登録手順と権限](https://learn.microsoft.com/en-us/azure/databricks/artifact-registry/get-started)

## この記事の全体像

Registry から登録成功の応答が返ったら、すぐに Sandbox を作成できるのでしょうか。初回の検証では、登録後に最初に確認した変換状態は UNSPECIFIED で、2版の SUCCESS を初めて観測したのは、それぞれ登録応答から約149秒後と約147秒後でした。

公式手順では Image Acceleration が SUCCESS になるまで待ちます。成功前の起動は試していません。登録者と管理者の比較は初回だけで、追試では同じアーカイブを再登録しました。

![Registry から登録成功の応答が返ったら、すぐに Sandbox を作成できるのでしょうか。初回の検証では、登録後に最初に確認した変換状態は UNSPECIFIED で、2版の SUCCESS を初めて観測したのは、それぞれ登録応答から約149秒後と約147秒後でした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/01-overview.png)

HTTP 201 と SUCCESS は別々の処理の結果です。

検証環境は Azure Databricks の Japan East、Premium です。2027年1月1日（UTC）に Databricks SDK for Python 0.180.0 を使いました。Sandbox は検証時点で Beta です。ワークスペースでプレビューを有効にし、稼働中の課金に注意してください。

実行結果の画像は、保存したログや転記した出力を端末に再表示して撮影しました。画像の左端は検証ログの行番号です。初回と追試は別に採番しています。時刻や識別子、パスは一部省略・置換しています。コードは読みやすく整理した抜粋で、掲載した形での一括実行はしていません。

## 同じパッケージを含む2版を作る

第1回の標準環境ではライブラリを実行時に追加しました。今回は DuckDB と Polars を最初から使えるように、Docker でイメージを作成しました。

Artifact Registry は、コンテナーイメージを Unity Catalog の管理下に置く機能です。ワークスペースとメタストアは同じ Japan East にありました。新規登録用のサービスプリンシパルには親の USE CATALOG と USE SCHEMA に加えて、検証用スキーマの CREATE VOLUME を付与しました。

Sandbox 用のイメージには linux/amd64、glibc 2.25 以上、実行可能な /bin/bash が必要です。ビルド中のパッケージ取得が失敗したため、事前に取得した wheel をビルド時にマウントしました。

```dockerfile
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN --mount=type=bind,source=wheels,target=/wheels \
    pip install --no-index --find-links=/wheels \
    duckdb==1.4.4 polars==1.38.1 polars-runtime-32==1.38.1
ARG MARK
RUN printf '%s\n' "$MARK" >/opt/image-version.txt
```

初回に検証した Dockerfile のベースイメージは digest で固定しました。BuildKit を有効にし、ビルドコンテキストの wheels ディレクトリに Python 3.12、Linux x86_64 対応の依存パッケージをそろえます。MARK を省くと版印が空になるため、末尾が v1、v2 になるようにビルド引数を変えます。次は説明用の名前を使った例です。

```bash
docker build --platform linux/amd64 --build-arg MARK=example-v1 -t example:v1 .
docker build --platform linux/amd64 --build-arg MARK=example-v2 -t example:v2 .
```

初回のビルド後に、コンテナー内で CPU アーキテクチャ、glibc、版印、DuckDB と Polars の順に確認しました。

![保存済み実行ログの抜粋。ローカルの Docker で確認した2版の出力です。末尾の2つの数値は DuckDB と Polars のバージョンです。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/02-log.png)

ローカルの Docker で確認した2版の出力です。末尾の2つの数値は DuckDB と Polars のバージョンです。

## docker push を使わずに登録した経緯

手元の Cloud 環境から docker push を実行すると、Forbidden が返りました。同じ接続先を curl で確認すると CONNECT の段階で 403 が返り、Registry 自体が認証を拒否したかどうかは判定できませんでした。一方、Azure の標準 Sandbox から同じ Registry の /v2/ へ接続すると HTTP 401 が返り、認証を求められました。

![保存済み実行ログの抜粋。検証時の出力を転記した抜粋です。最初の2行は Cloud 側、最後の 401 は Azure 側の応答です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/03-log.png)

検証時の出力を転記した抜粋です。最初の2行は Cloud 側、最後の 401 は Azure 側の応答です。

Sandbox 内では Docker のソケットが見つからず、既定の認証プロファイルも Docker credential helper の要件を満たしませんでした。

![保存済み実行ログの抜粋。ソケットと認証プロファイルに関するエラーです。検証時の出力から該当箇所を転記しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/04-log.png)

ソケットと認証プロファイルに関するエラーです。検証時の出力から該当箇所を転記しました。

そこで、Docker で作ったイメージをアーカイブにして転送し、前後で SHA-256 を照合しました。初回の転送前後の数値は記事用ログに残っていなかったため、追試では保存済みの同じアーカイブを新しい標準 Sandbox に転送し、手元と転送先の両方で計算しました。

![追試で手元と転送先のアーカイブの SHA-256 が全文一致](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/05-archive.png)

ここで照合したのは2版をまとめたアーカイブです。次に照合するマニフェストは版ごとに異なります。

## Registry API で登録する

Azure 内で登録用サービスプリンシパルの OAuth M2M 認証を使い、Registry HTTP API で各レイヤーとマニフェストを送信しました。マニフェストには、どのレイヤーでイメージを構成するかが記録されています。

1. イメージの設定と各レイヤーが Registry にあるかを HEAD で照会します。
2. 404 の場合は POST でアップロードを開始し、応答の送信先が対象 Registry 内であることを確認して PUT します。認証情報はログに出しません。
3. 版ごとにタグを指定してマニフェストを PUT します。送信したバイト列の SHA-256 と、応答の Docker-Content-Digest を比較します。

![保存済み実行ログの抜粋。各行の最初の digest は送信内容から計算した値、201 の右側は Registry が返した値です。両版とも全文で一致しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/06-log.png)

画像では digest を先頭8桁に短縮しています。初回の元ログ110、113行では、計算した digest と 201 の右側の digest がそれぞれ全文で一致しました。末尾の数値は Unix 時刻です。

ここで確認できたのは HTTP API での登録成功です。docker push コマンドによる登録は成功していません。

追試の初回は、親の権限を付与する処理で SDK の引数指定を誤り、HEAD が 403 になりました。引数を直して登録者に USE CATALOG、USE SCHEMA、CREATE VOLUME を付与し、再試行すると2版とも 201 が返りました。

![追試で権限設定前に HEAD が 403 となった出力](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/07-denied.png)

![権限設定後の追試で v1 と v2 のマニフェスト登録が 201](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/08-registered.png)

## 起動前に Image Acceleration の状態を確認する

登録後、Sandbox 向けの変換処理が自動で始まります。初回は登録者の認証で、版ごとの状態を約30秒間隔で取得しました。

```python
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
parent = "software-artifacts/catalog.schema.example"
for v in w.software_artifacts.list_software_artifact_versions(parent):
    print(v.digest, v.tags, v.as_dict().get("image_acceleration_details"))
```

![保存済み実行ログの抜粋。15時04分25秒には両版とも UNSPECIFIED でした。次の照会で初めて SUCCESS を確認しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/09-log.png)

15時04分25秒には両版とも UNSPECIFIED でした。次の照会で初めて SUCCESS を確認しました。ここにある demo と v1 は同じ版のタグです。タグを付け替える検証は第3回で扱います。

v1 の登録応答は 15時02分27秒、v2 は 15時02分29秒、最初の SUCCESS はどちらも 15時04分56秒でした。時刻は UTC です。約149秒と約147秒は**成功を観測するまでの時間**で、実際に変換が完了した瞬間は分かりません。

公式資料では、変換に15分以上かかることもあると説明しています。UNSPECIFIED は変換失敗を表す値ではありません。今回の秒数を固定の待ち時間にせず、登録応答または版一覧から取得した対象の digest が SUCCESS になったことを確認してから起動します。

追試では約15秒間隔で照会しました。各版の登録応答から最初に SUCCESS を観測するまで、v1 は約114秒、v2 は約128秒でした。15時51分19秒の照会では v1 だけが SUCCESS で、15時51分34秒には v2 でも SUCCESS を確認しました。初回とは別のスキーマに登録した2版が、どちらも SUCCESS に変わりました。

![追試での最初の照会と両版の SUCCESS 観測](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/10-ready.png)

起動には、親の USE CATALOG と USE SCHEMA、対象の READ VOLUME も必要です。Sandbox に渡す image_uri から Registry のホスト名は外します。実際の起動は第3回、権限による差は第5回で確認します。

## 登録者と管理者で版一覧を比べる

![保存済み実行ログの抜粋。同じイメージに対し、登録者の SDK と CLI には2版が表示されました。管理者の SDK の結果は空でした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-02-registry/images/11-log.png)

同じイメージに対し、登録者の SDK と CLI には2版が表示されました。管理者の SDK の結果は空でした。

この差の原因は特定できていません。対象が見つからないときには、一覧を取得したユーザーと登録者が同じかも確認します。第3回では、この2版のどちらから起動したかを版識別用のファイルで判定します。

## 参考資料

[Artifact Registry の登録手順と権限](https://learn.microsoft.com/en-us/azure/databricks/artifact-registry/get-started)

[カスタムイメージから Sandbox を作成する](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox-custom-image)

[Artifact Registry の概要と制限](https://learn.microsoft.com/en-us/azure/databricks/artifact-registry/)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/sandbox-02-registry/README.md)

#AzureDatabricks #Databricks #Sandbox #Docker #ArtifactRegistry
