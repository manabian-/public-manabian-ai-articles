# Azure Databricks Sandbox 検証シリーズ（全5回・第4回）　永続化で何が残るか。同じ ID での再開と別 ID での新規作成

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

同じイメージから作った Sandbox で、同じ ID を再開した場合と、別 ID を新規作成した場合を比べました。

[Azure Databricks Sandbox](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox)

## この記事の全体像

初回は永続ホームのファイルが同じ ID の再開後に残り、元の Sandbox を削除して別 ID で作成すると見つかりませんでした。追試では元の Sandbox を稼働させたままでも、別 ID からそのファイルは読めませんでした。永続化を無効にすると、停止要求自体が拒否されました。

公式資料では RUNNING の間は課金対象です。停止要求が拒否された場合は稼働状態を確認します。今回、課金額は測定していません。必要なファイルを退避し、不要になった検証用の環境は ID を確認して削除します。公式資料によると、既定の API スコープは作成時のトークンに依存します。

![A の再開と削除後の B の比較](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/01-overview.png)

初回はカスタムイメージと標準イメージをそれぞれ1回停止・再開しました。追試では v2 で永続化を有効にした環境の停止・再開を1回、無効にした別々の環境で停止要求を計2回試しました。

検証環境は Azure Databricks の Japan East、Premium です。2027年1月1日（UTC）に Databricks SDK for Python 0.180.0 を使いました。Sandbox は検証時点で Beta です。ワークスペースでプレビューを有効にし、稼働中の課金に注意してください。公式資料によると、Beta 終了時に Sandbox 内のデータが一度消去される可能性があります。重要な成果は作業中も随時、別の保存先に退避してください。

実行結果の画像は、保存したログや転記した出力を端末に再表示して撮影しました。画像の左端は検証ログの行番号です。初回と追試は別に採番しています。時刻や識別子、パスは一部省略・置換しています。コードは読みやすく整理した抜粋で、掲載した形での一括実行はしていません。

## 同じイメージから作る2つの環境

第3回で使った v2 の digest を固定し、永続化を有効にした Sandbox を A と呼びます。後で同じ設定で新規作成する Sandbox が B です。

```python
from databricks.sdk.service.sandbox import EnvironmentSpec, SandboxSpec, StorageSpec

spec = SandboxSpec(
    environment=EnvironmentSpec(image_uri=f"{image}@{digest}"),
    storage=StorageSpec(persistence_enabled=True),
)
```

image は Unity Catalog の3階層名、digest は sha256: を含む v2 の識別子です。公式資料では永続化する領域を /home/sandbox-agent としているため、保存先には絶対パスを使いました。

## A の初回起動と書き込み

呼び出し元で試験ごとに UUID を1つ生成して保持し、同じ値を各シェルの key に渡します。以下は Sandbox 内のシェルで実行する例です。書き込み前に版印とファイルの有無を調べます。

```bash
: "${key:?呼び出し元で生成した UUID の hex 値を渡してください}"
h="/home/sandbox-agent/h$key"
t="/tmp/t$key"
cat /opt/image-version.txt
for p in "$h" "$t"; do
  if test -e "$p"; then cat "$p"; else echo absent; fi
done
```

続けて同じシェルで書き込み、内容を読み戻します。

```bash
printf 'H%s\n' "$key" > "$h"
printf 'T%s\n' "$key" > "$t"
cat "$h" "$t"
```

再開後と B の作成後は、同じ key で最初の確認だけを繰り返します。書き込みは繰り返しません。

![保存済み実行ログの抜粋。174行目の absent はどちらも test -e で存在を確認できなかったという意味です。176行目では H と T で始まる値を読み戻せました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/02-log.png)

174行目の absent はどちらも test -e で存在を確認できなかったという意味です。176行目では H と T で始まる値を読み戻せました。

## A を停止して同じ ID で再開する

停止を要求し、状態が STOPPED に変わるのを待ちました。同じ ID で起動を要求し、RUNNING になってから、停止前と同じ順に版、ホーム、/tmp を読みました。

![保存済み実行ログの抜粋。ホームの H で始まる値は停止前と一致しました。T があった位置は absent に変わりました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/03-log.png)

ホームの H で始まる値は停止前と一致しました。T があった位置は absent に変わりました。

## B を新しく作る

A の結果を保存してから A を削除し、B を作成しました。B にはまだ何も書き込まず、A で使った2つのファイル名をそのまま探しました。

![保存済み実行ログの抜粋。B にも v2 の版情報はありましたが、A が実行時に書いた H と T はどちらも見つかりませんでした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/04-log.png)

B にも v2 の版情報はありましたが、A が実行時に書いた H と T はどちらも見つかりませんでした。

初回は A の削除と ID の変更が重なるため、B にファイルがない原因を ID の違いだけに絞ることはできません。

## 追試　A を削除せずに B を作ったらどうなるか

同じ v2 の digest と永続化設定で、新しい A と B を作りました。追試のログで pa が A、pb が B です。初回の absent は、アクセスできない場合とファイルが存在しない場合を区別できません。追試では次のように stat のエラーも記録しました。

```bash
for p in "$h" "$t"; do
  if test -e "$p"; then cat "$p"; else stat "$p" 2>&1 | cut -d: -f3; fi
done
```

![A の書き込み前は2件とも No such file or directory、書き込み後は H と T](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/05-pair-a.png)

A を起動したまま B を作り、同じ2つのパスを B、A の順に調べました。

![A は RUNNING。B で2ファイルが見つからず、直後に A で両方を読み取れた](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/06-pair-b.png)

B ではどちらも No such file or directory でした。直後に A で H と T を読めたため、A を削除しなくても今回の2ファイルは B から見えないことが分かりました。

B を削除してから A を停止し、同じ ID で再開しました。

![永続化を有効にした A は再開後も H が残り、T は存在しない](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/07-pair-on.png)

## 追試　永続化を無効にすると停止できるか

新たに v2 で `StorageSpec(persistence_enabled=False)` を指定し、ホームと /tmp に書き込んでから停止を要求しました。

![1回目。無効設定で書き込み後に StopSandbox が BadRequest](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/08-off1.png)

1回目は停止が拒否されました。そこで同じ設定でもう一つ作成し、拒否直後の状態とファイルの内容を調べました。

![2回目も停止要求が拒否され、直後も RUNNING で H と T を読み取れた](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/09-pair-off.png)

2回とも StopSandbox に対する応答は BadRequest でした。エラーには、ホームを永続化しない場合は StopSandbox がサポートされず、作成と削除で管理するように記載されています。2回目の拒否直後は RUNNING のままで、H と T の両方を読めました。**停止していないため、これは再開後の保持を示す結果ではありません。** 検証後は対象を削除しました。

## 標準イメージと共有領域でも試す

永続化を有効にした標準イメージでも、明示的な停止・再開を1回試しました。

![保存済み実行ログの抜粋。標準イメージで再開後に読み取れたのはホームのファイルだけでした。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/10-log.png)

標準イメージで再開後に読み取れたのはホームのファイルだけでした。画像05の pa が再開した環境で、pb は別の標準環境です。H の値は元ログ88行と91行で全文が一致しました。

さらに、標準環境を2つ使い、一方から /Workspace と /Volumes に検証用の文字列を書き、もう一方から読み取りました。両方の Sandbox を操作したのは同じ利用者です。別の利用者との共有は試していません。

/Workspace と /Volumes は永続ホームとは別に管理されます。利用者のアクセス権に加えて、Sandbox にマウントするための API スコープも確認します。

![比較テーブル　パス、必要なスコープ（いずれか）](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/11-table.png)

![保存済み実行ログの抜粋。先頭の 0 は書き込み側、1 は読み取り側です。後半の True は読み取った値が期待値と一致したことを示します。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-04-storage/images/12-log.png)

先頭の 0 は書き込み側、1 は読み取り側です。後半の True は読み取った値が期待値と一致したことを示します。

先頭が 0 の行の False は、書き込み時の空の標準出力と読み取り用の期待値を比較した結果です。書き込みコマンドの終了コードはどちらも 0 でした。

中断した作業を同じ環境で続けるなら永続ホーム、依存パッケージを毎回そろえるならカスタムイメージ、別の環境へ成果物を渡すなら権限を設定した共有領域が候補になります。公式資料では Sandbox を削除すると永続ホームも削除されるため、重要なファイルは作業中から随時、別の保存先にも退避します。

## 参考資料

[Azure Databricks Sandbox](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox)

[Python SDK で Sandbox を管理する](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox-usage-guide)

[カスタムイメージから Sandbox を作成する](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox-custom-image)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/sandbox-04-storage/README.md)

#AzureDatabricks #Databricks #Sandbox #ストレージ #コンテナー
