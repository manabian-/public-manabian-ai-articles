# Databricks で Terraform State をどこに保存する？ Workspace Files と Volumes で3通りを検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Workspace Files と Unity Catalog Volumes で Terraform の State を保存・更新したときの挙動を検証します。

[Databricks｜Workspace Files の概要](https://docs.databricks.com/aws/en/files/workspace)

[Databricks｜Unity Catalog Volumes のファイル操作と制約](https://docs.databricks.com/aws/en/volumes/volume-files)

[HashiCorp｜Terraform の local backend](https://developer.hashicorp.com/terraform/language/backend/local)

## この記事の全体像

Databricks のサーバーレスジョブで Terraform を動かすとき、次のジョブに State を引き継ぐにはどうすればよいでしょうか。今回の検証では、Workspace Files への直接保存と、ローカルで作成した State を Unity Catalog Volumes にコピーする方法で引き継げました。Volumes に直接保存すると、初回は読み戻し、更新時は再書き込みで失敗しました。

![Workspace Files への直接保存と Volumes へのコピーは成功し、Volumes への直接保存は失敗](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/a17e3e6d5d8388ef5c9b927dba02d76942e00021/articles/note/2026/202612/databricks-terraform-state/images/01-overview.png)

更新後の別ジョブで、Workspace Files とコピー方式は差分ゼロ、Volumes への直接保存は変更1件でした。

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

**コピー失敗の試験**　ローカルで `third` への更新に成功した後、正本とは別のパスを指定し、Volumes の存在しない親ディレクトリに書き込むと、コピーが失敗しました。`errored.tfstate` は生成されず、正本は書き込み対象外のため `second` のままでした。正本の上書き途中で失敗した場合に何が残るかは未検証です。ローカルの State を同じ Volume の別名に退避し、内容がバイト単位で一致することを確認しました。

**運用上の提案**　上書き前に正本のバックアップを別名で保存し、コピー先の照合が終わるまでローカルの State を残します。失敗時には再実行を止め、ローカルの State と、生成されていれば `errored.tfstate` を、正本を上書きせずにアクセス制限のある場所に保全します。Volume 全体が使えない場合やジョブが突然停止した場合の復旧は未検証です。

複数のジョブが同じ State を更新する場合、コピー方式では取得から書き戻しまでを通して排他制御が必要です。Workspace Files への直接保存も、別ジョブとの同時更新は未検証です。

## 参考資料

[HashiCorp｜State と機密情報の取り扱い](https://developer.hashicorp.com/terraform/language/state/sensitive-data)

[Databricks｜Workspace Files の概要](https://docs.databricks.com/aws/en/files/workspace)

[Databricks｜Unity Catalog Volumes のファイル操作と制約](https://docs.databricks.com/aws/en/volumes/volume-files)

[HashiCorp｜Terraform の local backend](https://developer.hashicorp.com/terraform/language/backend/local)

[Terraform v1.14.7｜State の書き込み処理](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/states/statemgr/filesystem.go#L191-L224)

[Terraform v1.14.7｜同じファイルからの読み戻し処理](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/states/statemgr/filesystem.go#L283-L294)

[Terraform v1.14.7｜バックエンド移行時の旧 State の消去条件](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/command/meta_backend.go#L1227-L1254)

[Terraform v1.14.7｜ローカルパスの重複判定](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/backend/local/backend.go#L460-L487)

#Databricks #Terraform #UnityCatalog #IaC #クラウド
