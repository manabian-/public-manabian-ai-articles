# Azure Databricks Sandbox 検証シリーズ（全5回・第5回）　一覧にあるイメージから起動できないのはなぜか。Unity Catalog の権限を比較

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Azure Databricks の Artifact Registry で、Unity Catalog の権限を変えてイメージの閲覧、Sandbox の起動、イメージの更新を検証しました。

[Artifact Registry の登録手順と権限](https://learn.microsoft.com/en-us/azure/databricks/artifact-registry/get-started)

## この記事の全体像

イメージの詳細を開ける利用者は、その版から Sandbox を作成できるでしょうか。親の利用権限に READ METADATA だけを加えた場合は詳細まで取得できましたが、起動は拒否されました。READ VOLUME だけを加えた場合は、一覧取得から起動まで成功しました。

追試の3回の照会は、新しい非所有者に READ VOLUME を1回付与してから繰り返したものです。親の利用権限に READ VOLUME だけを追加した起動試験は、初回と追試で各1回です。初回と追試は異なるスキーマで実施しました。

![イメージの詳細を開ける利用者は、その版から Sandbox を作成できるでしょうか。親の利用権限に READ METADATA だけを加えた場合は詳細まで取得できましたが、起動は拒否されました。READ VOLUME だけを加えた場合は、一覧取得から起動まで成功しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/01-overview.png)

初回の起動の比較では、同じ非所有者にスキーマ単位で権限を付与しました。後半の登録と更新では別の3つのサービスプリンシパルを使いました。

検証環境は Azure Databricks の Japan East、Premium です。2027年1月1日（UTC）に Databricks SDK for Python 0.180.0 を使いました。Sandbox は検証時点で Beta です。ワークスペースでプレビューを有効にし、稼働中の課金に注意してください。

実行結果の画像は、保存したログや転記した出力を端末に再表示して撮影しました。画像の左端は検証ログの行番号です。初回と追試は別に採番しています。時刻や識別子、パスは一部省略・置換しています。コードは読みやすく整理した抜粋で、掲載した形での一括実行はしていません。

## まず標準の Sandbox を起動する

イメージの権限を調べる前に、検証用のサービスプリンシパルが標準環境を作成できるかを確認しました。第3回で登録者が起動できた v2 を、今回は所有者ではないこの利用者で試します。

![保存済み実行ログの抜粋。標準環境は RUNNING になり、コマンドが ready を返しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/02-log.png)

標準環境は RUNNING になり、コマンドが ready を返しました。

カタログの USE CATALOG とスキーマの USE SCHEMA は全条件で固定しました。各条件で実効権限を確認し、認証し直してから、対象が一覧にあるか、詳細が取得できるか、既知の digest で新規起動できるかを順に試しました。スキーマに付与した権限は将来作成される対象にも及びます。検証専用のスキーマを使い、相互に更新を許可しない登録者はスキーマを分けます。

## 初回の起動試験　親の利用権限だけの場合

一覧と詳細を調べる部分の抜粋です。起動は別の処理で試します。

```python
artifacts = w.software_artifacts
parent = "schemas/catalog.schema"
name = "software-artifacts/catalog.schema.example"
visible = any(x.name == name for x in artifacts.list_software_artifacts(parent))
print(visible)
detail = artifacts.get_software_artifact(name)
```

w は検証用の非所有者として認証した WorkspaceClient です。実際の試験では詳細取得で例外が発生しても、起動を別に試しました。

![保存済み実行ログの抜粋。対象は一覧に現れず、詳細取得と起動はともに拒否されました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/03-log.png)

対象は一覧に現れず、詳細取得と起動はともに拒否されました。

## READ METADATA だけを追加する

一覧に対象が現れ、詳細と2版の情報が取得できました。起動要求には事前に控えておいた v2 の digest を使いました。

![保存済み実行ログの抜粋。list と get が True でも、起動要求には PermissionDenied が返りました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/04-log.png)

list と get が True でも、起動要求には PermissionDenied が返りました。

## READ VOLUME だけに変える

READ METADATA を外し、READ VOLUME を付与しました。起動後に /opt/image-version.txt を読んで、期待した版かどうかも確かめます。

![保存済み実行ログの抜粋。一覧と詳細を取得でき、起動した Sandbox で v2 の文字列も確認できました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/05-log.png)

一覧と詳細を取得でき、起動した Sandbox で v2 の文字列も確認できました。

## 両方を付けた後、権限を元に戻す

![保存済み実行ログの抜粋。両方を付けた状態では v2 が起動しました。両方を外すと、再び一覧から消え、起動も拒否されました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/06-log.png)

両方を付けた状態では v2 が起動しました。両方を外すと、再び一覧から消え、起動も拒否されました。

![比較テーブル　初回の追加権限（実行順）、一覧に表示、詳細取得、v2 から新規作成](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/07-table.png)

公式の権限表では、親の利用権限に加え、イメージや版の探索に READ METADATA、ワークロードでの利用に READ VOLUME が挙げられています。初回の試験は各条件1回です。READ METADATA を外し、READ VOLUME だけの状態を確認してから一覧を取得するまで約7秒でした。前の権限の影響が残っていた可能性を調べるため、付与の順序を変えました。

## 追試　READ METADATA を一度も付与しなかったらどうなるか

別の検証用スキーマと、新規作成した非所有者を使いました。この主体には試験中に READ METADATA を付与していません。親の利用権限だけの時点では対象が一覧に出ず、詳細取得は拒否されました。

![追試の初期状態で list False、get PermissionDenied](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/08-baseline.png)

READ VOLUME だけを追加しました。付与後に毎回認証し直し、間隔を空けて3回照会しました。

![追試1回目と2回目の一覧、詳細、版数](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/09-read12.png)

![追試3回目の一覧と詳細、D2 からの起動と v2 の読み取り](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/10-read3.png)

一覧を取得した時刻は UTC で 15:49:51、15:50:20、15:51:31 です。3回とも対象が一覧に現れ、詳細と2版を取得できました。変換完了後に起動も1回試し、v2 を読み取れました。

![READ VOLUME を取り消した後は list False、get PermissionDenied](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/11-revoked.png)

READ VOLUME を外すと再び一覧から消えました。追試でも READ METADATA の個別付与なしで表示できたため、初回の付与順序だけでは結果を説明できません。READ VOLUME だけで表示できたのはこの環境での観測です。公式の権限表は探索に READ METADATA を挙げています。ほかのクライアントへの適用や権限の反映時間は未確認です。

## 初回の更新試験　WRITE VOLUME だけで更新できるか

更新の試験では別の3つのサービスプリンシパルを用意しました。親の権限だけ、WRITE VOLUME を追加、CREATE VOLUME を追加の3条件で、新しい名前への登録と、他者が所有するイメージへの版追加・タグ移動を試しました。

![親の利用権限だけでの新規名と既存名の結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/12-plain.png)

![保存済み実行ログの抜粋。新規名では CREATE VOLUME を追加した利用者の登録が 201 でした。WRITE VOLUME だけで既存名に送ると、レイヤーの存在確認で HEAD 403 が返りました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/13-log.png)

新規名では CREATE VOLUME を追加した利用者の登録が 201 でした。WRITE VOLUME だけで既存名に送ると、レイヤーの存在確認で HEAD 403 が返りました。

親の利用権限だけの場合と WRITE VOLUME だけを追加した場合、新規名へのアップロード開始はどちらも 403 でした。この3条件とは別に、READ VOLUME と WRITE VOLUME を両方追加した場合も、新規名への登録は同じ段階で拒否されました。

![CREATE VOLUME のみで既存名の HEAD は2件とも 403。302行からは別条件](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/14-creator.png)

creator は新規名への登録に成功しましたが、他者の既存名への版追加とタグ移動はどちらも HEAD で 403 でした。302行からは READ VOLUME と WRITE VOLUME を付与した writer の結果です。

既存名への HEAD 403 だけで「更新が禁止された」と結論づけると、どのリクエストが失敗したのかを見落とします。今回のクライアントは、アップロードする前に同じレイヤーがあるかを調べます。HEAD で止まった試験では、更新を確定するリクエストをまだ送っていません。

## 読み取りを固定して書き込み権限だけを変える

先ほど WRITE VOLUME だけを追加した更新担当者から、その権限を外しました。以降の2条件ではこの担当者を使い、まず READ VOLUME だけを追加しました。追加版の送信先とタグ移動の対象は別々に用意し、それぞれ次の比較でも同じ対象を使いました。この後の画像の other_plain と alias_plain は操作対象の名前です。どちらも操作したのは writer です。

![保存済み実行ログの抜粋。版追加はアップロード開始の POST、タグ移動はマニフェスト登録の PUT で 403 になりました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/15-log.png)

版追加はアップロード開始の POST、タグ移動はマニフェスト登録の PUT で 403 になりました。

次に READ VOLUME を維持して、WRITE VOLUME を追加しました。

![変更後の版とタグを所有者が照合した初回の出力](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/16-log.png)

変更前後を比べるため、ログ321行を加えて抜粋しました。

![321行の変更前の alias と、READ VOLUME と WRITE VOLUME を付与した後の登録結果及び変更後の対応](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/17-alias.png)

両方とも 201 が返りました。所有者が版一覧を照合すると、追加版に added が付き、別の対象では alias が v1 から v2 に移っていました。321行では alias が旧版に付き、345行では新版に付いています。

## 拒否されたリクエストを比較する

次のテーブルでは、親の利用権限を省き、READ、WRITE、CREATE はそれぞれ VOLUME 権限を示します。201 はマニフェスト登録の成功です。

![比較テーブル　担当者と追加権限、新規名、既存名に版追加、タグ移動](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/0e1308009cc623988929272cfb38dc209500d875/articles/note/2027/202701/sandbox-05-permissions/images/18-table.png)

最初の3行は担当者と対象が異なります。最後の2行の既存名の比較では、操作ごとに対象を固定しました。最終行の新規名への登録は別試験です。

公式資料では新しい名前への登録には CREATE VOLUME、版追加やタグ移動には WRITE VOLUME が挙げられています。今回のクライアントは更新の前にレイヤーを照会します。そのため、HEAD で拒否された場合は、更新自体が許可されるかまでは判定できません。

この比較から言えるのは、今回の手順で読み取りができる状態に書き込み権限を加えると、2つの更新が成功したことです。HEAD を使わないクライアントでも READ VOLUME が必須かは未確認です。

イメージを使う人から「アクセスできない」と聞いたら、まず一覧、詳細、起動のどこで止まったかを確認します。登録する人なら、さらに失敗した HTTP メソッドと処理の段階を確認すると、次に調べる権限を絞り込めます。

## 参考資料

[Artifact Registry の登録手順と権限](https://learn.microsoft.com/en-us/azure/databricks/artifact-registry/get-started)

[カスタムイメージから Sandbox を作成する](https://learn.microsoft.com/en-us/azure/databricks/compute/serverless/sandbox-custom-image)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/sandbox-05-permissions/README.md)

#AzureDatabricks #Databricks #Sandbox #UnityCatalog #アクセス制御
