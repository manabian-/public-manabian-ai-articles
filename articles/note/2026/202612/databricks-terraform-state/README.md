# Databricks で Terraform State をどこに保存する？ Workspace Files と Volumes で3通りを検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Workspace Files と Unity Catalog Volumes で Terraform の State を保存・更新したときの挙動を検証します。

[Databricks｜Workspace Files の概要](https://docs.databricks.com/aws/en/files/workspace)

[Databricks｜Unity Catalog Volumes のファイル操作と制約](https://docs.databricks.com/aws/en/volumes/volume-files)

[HashiCorp｜Terraform の local backend](https://developer.hashicorp.com/terraform/language/backend/local)

## この記事の全体像

Databricks で2つのジョブが同じ Terraform State を更新すると、両方の `apply` が成功しても先に保存した値が消えました。Workspace Files への直接保存と Unity Catalog Volumes へのコピーで確認した結果です。Workspace Files への直接保存で、Terraform にファイルサイズの上限を設けると、正本と退避ファイルの両方が途中で切れました。

![Workspace Files 直接と Volumes コピーは順次更新に成功したが競合が発生。Volumes 直接は保存エラー](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/3f66a833d968ea687e4cbac871e662e66639d1c4/articles/note/2026/202612/databricks-terraform-state/images/01-overview.png)

保存先を決める際は、別ジョブからの更新を防ぐ方法と、書き込みが途切れたときの復元元も確認します。

## 何をもって「引き継げた」と判断したか

Terraform は、構成に書いたリソースと実際に管理する対象との対応を State に記録します。前回の State を読み込めなければ、作成済みのリソースが次の実行で新規作成の対象になることがあります。

検証環境は Databricks on AWS のサーバーレスジョブと Terraform CLI v1.14.7 です。追加試験の3ジョブは ARM64 で動作しました。サーバーレス環境のバージョンは未記録です。外部のインフラを作らずに試せる組み込みリソース `terraform_data` を使いました。

初回試験では、`apply` が正常に終了し、別ジョブで同じ構成の `plan` に差分が出ないことを成功条件としました。

2026年12月31日（日本時間）の追加試験では、作成、更新、照合を3つのジョブに分けました。最初に入力値を `first` として保存し、次に `second` に更新します。最後のジョブで `terraform state pull` を実行し、State の系統を示す `lineage`、更新番号の `serial`、リソース ID、入力値を照合してから、`second` の構成で `plan` を実行しました。

**直接更新の条件**　Volumes では初回の直接保存に失敗したため、追加試験の開始時だけ、ローカルで正常に作成した State を Volumes にコピーしました。更新と照合では Volumes を直接指定しています。

**保存先の権限**　ローカルの State には機密値が平文で含まれることがあります。通常の保存先、作業用コピー、バックアップ、退避先のすべてで読み書きできる主体を必要最小限に絞ります。

## ① Workspace Files に直接保存する

Terraform の `local` バックエンドの保存先に、Workspace Files のパスを指定します。以下は検証用パスを置き換えた設定例です。

```hcl
terraform {
  backend "local" {
    path = "/Workspace/Users/<user>/terraform/terraform.tfstate"
  }
}
```

初回の保存と別ジョブでの読み込みに成功しました。追加試験では `serial` が 1 から 3 に進み、3つ目のジョブで `second` を取得しました。`lineage` とリソース ID は初回から変わらず、`plan` に差分はありませんでした。

## ② Unity Catalog Volumes に直接保存する

保存先を `/Volumes/<catalog>/<schema>/<volume>/terraform.tfstate` に変えると、初回の `apply` は終了コード 1 で失敗しました。ところが、ジョブが終わってからファイルを開くと State があり、別ジョブの `plan` でも差分はありませんでした。それでも `apply` が異常終了したため、保存には失敗したと判断しました。

### 初回はファイルを閉じる前に読み戻せなかった

**実測**　Terraform のログには、State の書き込みに続いて最新の State を読み直す処理が記録され、その直後に `no such file or directory` が出ていました。

Python で同じ順序のファイル操作を試すと、新規ファイルへの書き込みと `fsync()` は成功しました。ファイルを開いたまま先頭に戻って読むと `ENOENT` が返り、2秒待っても同じでした。いったん閉じてから開くと、書いた内容を読めました。

**推測**　今回の Volumes では、新規ファイルの内容を読み取れるようになるタイミングが、Terraform が読み戻すタイミングより遅かったと考えられます。ファイルを閉じた後に読めた事実だけでは、Databricks 内部で書き込みがいつ確定したかまでは分かりません。

### 更新時は同じファイルへの再書き込みに失敗した

当初は初回失敗後に残った State を同じジョブで更新したため、失敗の影響を切り分けられませんでした。そこで、正常に作成した State から別ジョブで更新する試験を追加しました。

**実測**　追加試験でも `apply` は `operation not supported` で失敗しました。退避ファイル `errored.tfstate` を開くと `second`（serial 3）、Volumes の保存先には `first`（serial 1）が残っていました。両者の `lineage` とリソース ID は一致しました。

![別ジョブで Workspace Files とコピー方式は second、serial 3、差分なし。Volumes 直接は first、serial 1、変更1件](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/a17e3e6d5d8388ef5c9b927dba02d76942e00021/articles/note/2026/202612/databricks-terraform-state/images/02-update.png)

次のジョブが Volumes から直接読み込んだのは更新前の値で、`plan` は変更1件を示しました。

**仕様と実装**　Databricks は、Volumes への直接追記と非連続な書き込みをサポートしていません。Terraform v1.14.7 はファイルの先頭に戻り、サイズをゼロにして State を書き直します。

**実測**　Python でも既存ファイルを開いたまま同じ操作を繰り返すと、2回目の書き込みで `Errno 95` が出ました。

既存ファイルを使った Python の試験では、1回目の書き込み後に `fsync()` が成功し、新しい値を読めました。ところが、2回目の書き込みとファイルを閉じる処理が失敗した後、開き直すと元の値が残っていました。別の試験で1回だけ書いて閉じた場合は、新しい値が残りました。

**推測**　この結果から、再書き込みが Volumes の制約に触れた可能性があります。公式資料は、ファイルを空にしてから書き直す操作を個別に説明していません。初回の読み戻しエラーまで同じ制約で説明できるかは未確認です。

## ③ ローカルで State を作成し、Volumes にコピーする

Terraform が読み書きする場所をジョブの `/tmp` 配下に変えます。Volumes はジョブ間でファイルを受け渡すために使います。

初回の試験では、別ジョブで復元した State の読み取り時に `JSONDecodeError` が発生しました。復元先を作業ディレクトリ直下の `terraform.tfstate` から `staged.tfstate` に変えると、同じリソース ID を取得でき、`plan` の差分もなくなりました。

追加試験では `staged.tfstate` を使ってローカルで更新し、ファイルを閉じた後に Volumes に書き戻しました。コピー元とコピー先のバイト列が一致し、別ジョブでも `second`（serial 3）を取得できました。初回の `lineage` とリソース ID は維持され、差分はゼロでした。

### 復元したファイルが init で空になる条件

ここからのパス比較とコピー失敗の試験は、先の3ジョブとは別のジョブで実施しました。このジョブの CPU は未記録です。

更新後の同じ State を、新しい作業ディレクトリにそれぞれ復元しました。4条件とも `terraform init` の終了コードは 0 でした。

![838バイトの State は作業ディレクトリ直下の terraform.tfstate を絶対パスで指定した場合だけ0バイトになり、相対パス、設定省略、別名の絶対パスでは838バイトを維持](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/a17e3e6d5d8388ef5c9b927dba02d76942e00021/articles/note/2026/202612/databricks-terraform-state/images/03-init.png)

図の相対パスは `path = "terraform.tfstate"`、既定の設定はバックエンドの指定を省いた場合です。

**実測**　作業ディレクトリ直下の `terraform.tfstate` を復元してから、その絶対パスを `local` バックエンドに指定すると、`init` 後にファイルが空になりました。`state pull` も終了コード 0 で出力は空でした。空の出力を JSON として解析すると、先のエラーを説明できます。更新前の836バイトの State でも、絶対パスでの同名復元は2回とも0バイトになりました。

**原因の見立て**　Terraform v1.14.7 の初期化処理は移行元と移行先のパスを比較し、重複がないと判定すると古い State を消去します。絶対パスの試験では古い State を削除するログが出ました。相対パスでは同じ保存先と判定し、削除を省いたログが出ました。同じファイルを指すパスの表記の違いが、この結果につながったと考えられます。

この条件で復元を試す場合は、原本を別に保管し、作業用に `staged.tfstate` などの別名を使います。`init` 後に期待する State を読めなければ、`apply` に進みません。

## ジョブの成功表示だけでは判断できない

今回の検証用ノートブックは、各方式のエラーを記録して次の試験に進む作りです。ジョブ全体が成功と表示されても、個々の `apply` が失敗したケースがあります。

**コピー失敗の試験**　ローカルで `third` への更新に成功した後、正本とは別のパスを指定し、Volumes の存在しない親ディレクトリに書き込むと、コピーが失敗しました。`errored.tfstate` は生成されず、正本は書き込み対象外のため `second` のままでした。ローカルの State を同じ Volume の別名に退避し、内容がバイト単位で一致することを確認しました。

## 同じ State を更新する2つのジョブをロックできるか

**Workspace Files への直接保存では、同一ジョブ内の別プロセスによる `plan` はロックで拒否されましたが、別ジョブの `apply` は成功しました。** ここからの試験も Terraform v1.14.7 と Databricks on AWS のサーバーレスジョブ（ARM64）で実施しました。

Terraform の `local` バックエンドは OS の機能でファイルをロックします。ジョブ A の `apply` に待機用のリソースを加え、`local-exec` の途中で処理を止めました。この間に、同じジョブの別プロセスから同じ作業先に対して `plan -lock-timeout=0s` を実行すると、3方式とも `Error acquiring the state lock` が出ました。

次に独立したジョブ B から `apply -lock-timeout=0s` を実行し、B が完了してから A の待機を解除しました。両ジョブは同じリソースに異なる入力値を指定しています。コピー方式では、それぞれが待機前に取得した作業用ファイルを使い、成功後に同じ保存先へ書き戻しました。この方式では A と B がロックするのはそれぞれの `/tmp` にある別ファイルで、Volumes 上の正本には Terraform のロックがかかりません。

![同じジョブ内の plan はロックエラー。Workspace Files 直接と Volumes コピーでは別ジョブ B の値 b をジョブ A の値 a が上書き](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/3f66a833d968ea687e4cbac871e662e66639d1c4/articles/note/2026/202612/databricks-terraform-state/images/04-lock.png)

Workspace Files 直接と Volumes コピーでは、B の完了時に `b`（serial 3）、A の完了後に別ジョブで読むと `a`（serial 4）でした。両方式とも A と B の終了コードは 0 です。`serial` が 3 から 4 に進んでも、A が B の変更を取り込んだとは判断できません。

Volumes への直接保存では、B も書き込みまで進みましたが、両方とも `operation not supported` で失敗しました。保存先には元の `old` が残り、ロックによる拒否は確認できませんでした。

各方式で競合させたのは1組ずつです。この結果から他の実行環境のロック挙動までは判断できません。今回の環境で同じ State を共有するなら、**取得前から保存後の照合まで、更新するジョブを1つに限定**します。複数のジョブ定義や手動実行がある場合は、すべての更新経路で共通の排他制御が必要です。

## 上書きが半分で止まったら何が残るか

Python で更新後の先頭416バイトを書いた時点で処理を止めると、Workspace Files と Volumes の両方で、別ジョブから読み直しても正本は416バイトのままでした。更新前のファイルも更新後のファイルも832バイトです。

**試験方法**　ローカルで作成した更新前の `old` と更新後の `new` を別名で保管し、正本に `old` を置きました。Python の子プロセスが正本を上書きモードで開き、`new` の先頭416バイトを書いて `fsync()` を実行しました。そこで自分自身を `SIGKILL` で終了する場合と、半分のままファイルを閉じる場合を各保存先で1回ずつ試しました。

4件とも残った内容は `new` の先頭半分と完全に一致し、JSON として読み取れませんでした。書き込みプロセスを止めた試験で、ジョブ全体の停止やストレージ障害は再現していません。

![4件とも先頭416バイトが残った。更新前の完全版では plan は差分あり、更新後の完全版では差分なし](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/3f66a833d968ea687e4cbac871e662e66639d1c4/articles/note/2026/202612/databricks-terraform-state/images/05-recovery.png)

復旧用ジョブでは、破損ファイルを別名で保全してから2種類の完全版を順に戻し、いずれも `new` を期待する構成で照合しました。Volumes はローカルにコピーして確認しています。

更新前の完全版では `plan -detailed-exitcode` が 2（差分あり）、更新後の完全版では 0（差分なし）でした。さらに別のジョブで4件とも `new`（serial 3）と差分ゼロを確認しました。**更新後の完全版を事前に残していた**ため、途中までのファイルから内容を推定する必要はありませんでした。

## Terraform 自身の書き込みが失敗した場合

Workspace Files への直接保存では、Terraform を動かす子プロセスだけに、1ファイルあたり4,096バイトの上限（`RLIMIT_FSIZE`）を設けました。更新前の State は832バイトです。入力値を8,000文字に増やすと、`apply` は終了コード 1 で失敗しました。

この上限は同じプロセスが `/tmp` に書き出す退避ファイルにも適用されます。正本と `errored.tfstate` はどちらも4,096バイトで途切れました。一方、Terraform が作った `.backup` は更新前の State とバイト単位で一致しました。

**旧版からの復旧**　別ジョブで壊れた正本を保全し、バックアップを戻すと `plan` に差分が出ました。今回は外部リソースを変更しない `terraform_data` だけを対象に、上限のない別ジョブで再適用しました。更新後は16,826バイト、serial 3 となり、`plan` の差分はなくなりました。

**標準エラー出力からの取り出し確認**　同じ上限を設けた別試験では、子プロセスの標準エラー出力を直接受け取り、更新後の State を取り出せました。`lineage`、リソース ID、入力値を確認し、同じジョブ内の別ディレクトリで読み込むと差分ゼロでした。正本への書き戻しや、保存されたジョブログからの復元は試していません。

常に完全な State が出力される保証はありません。標準エラー出力にも機密値が含まれ得るため、ログの閲覧権限と保存先にも注意が必要です。

## 障害が起きたときの判断

まず自動再試行と他の書き込みを止め、壊れた正本、バックアップ、作業用コピー、退避ファイルをアクセス制限のある別の場所に保全します。ファイル名や更新時刻だけで採用する版を決めず、JSON として読めるか、対象の `lineage` とリソース ID が一致するかを確認します。

実際のクラウドリソースは、State の保存が失敗する前に変更されている可能性があります。旧版を戻してすぐに `apply` すると、作成済みのリソースを再作成しかねません。実リソースと候補の State を照合し、`plan` の差分を確認してから復旧方法を決めます。今回の差分ゼロは組み込みリソースでの結果です。

## 参考資料

[HashiCorp｜State のロック](https://developer.hashicorp.com/terraform/language/state/locking)

[HashiCorp｜State と機密情報の取り扱い](https://developer.hashicorp.com/terraform/language/state/sensitive-data)

[Databricks｜Workspace Files の概要](https://docs.databricks.com/aws/en/files/workspace)

[Databricks｜Unity Catalog Volumes のファイル操作と制約](https://docs.databricks.com/aws/en/volumes/volume-files)

[HashiCorp｜Terraform の local backend](https://developer.hashicorp.com/terraform/language/backend/local)

[Terraform v1.14.7｜State の書き込み処理](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/states/statemgr/filesystem.go#L191-L224)

[Terraform v1.14.7｜同じファイルからの読み戻し処理](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/states/statemgr/filesystem.go#L283-L294)

[Terraform v1.14.7｜バックエンド移行時の旧 State の消去条件](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/command/meta_backend.go#L1227-L1254)

[Terraform v1.14.7｜ローカルパスの重複判定](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/backend/local/backend.go#L460-L487)

#Databricks #Terraform #UnityCatalog #IaC #クラウド
