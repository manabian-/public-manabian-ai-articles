# Databricks で Terraform State をどこに保存する？ Workspace Files と Volumes で3通りを検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Workspace Files と Unity Catalog Volumes で Terraform の State を保存・更新したときの挙動を検証します。

[Databricks｜Workspace Files の概要](https://docs.databricks.com/aws/en/files/workspace)

[Databricks｜Unity Catalog Volumes のファイル操作と制約](https://docs.databricks.com/aws/en/volumes/volume-files)

[HashiCorp｜Terraform の local backend](https://developer.hashicorp.com/terraform/language/backend/local)

## この記事の全体像

Databricks のサーバーレスジョブで Terraform を動かすとき、次のジョブに State を引き継ぐにはどうすればよいでしょうか。今回の検証では、Workspace Files への直接保存と、ローカルで作成した State を Unity Catalog Volumes にコピーする方法で引き継げました。Volumes に直接保存すると、初回は読み戻し、更新時は再書き込みで失敗しました。

![Workspace Files への直接保存と Volumes へのコピーは成功し、Volumes への直接保存は失敗](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9653c5305dbf98b86ecf7c4d3246f3ab244a2c3f/articles/note/2026/202612/databricks-terraform-state/images/01-overview.png)

コピー方式で確認したのは初回保存と復元までです。

## 何をもって「引き継げた」と判断したか

Terraform は、構成に書いたリソースと実際に管理する対象との対応を State に記録します。前回の State を読み込めなければ、作成済みのリソースが次の実行で新規作成の対象になることがあります。

検証環境は Databricks on AWS のサーバーレスジョブと Terraform CLI v1.14.7 です。外部のインフラを作らずに試せる組み込みリソース `terraform_data` を使いました。

最初のジョブで `terraform apply` を実行し、別のジョブで同じ構成を使って `terraform plan` を実行しました。State の系統を示す `lineage`、更新番号の `serial`、リソース ID が一致し、変更予定がゼロであることに加え、初回の `apply` が正常に終了することも成功の条件としました。

## ① Workspace Files に直接保存する

Terraform の `local` バックエンドの保存先に、Workspace Files のパスを指定します。以下は検証用パスを置き換えた設定例です。

```hcl
terraform {
  backend "local" {
    path = "/Workspace/Users/<user>/terraform/terraform.tfstate"
  }
}
```

初回の保存と別ジョブでの読み込みに成功しました。さらに入力値を変えた更新試験でも、保存先に新しい値が残りました。単独のジョブで試すなら、3方式の中で手順が最も少ない方法です。

## ② Unity Catalog Volumes に直接保存する

保存先を `/Volumes/<catalog>/<schema>/<volume>/terraform.tfstate` に変えると、初回の `apply` は終了コード 1 で失敗しました。ところが、ジョブが終わってからファイルを開くと State があり、別ジョブの `plan` でも差分はありませんでした。それでも `apply` が異常終了したため、保存には失敗したと判断しました。

### 初回はファイルを閉じる前に読み戻せなかった

**実測**　Terraform のログには、State の書き込みに続いて最新の State を読み直す処理が記録され、その直後に `no such file or directory` が出ていました。

Python で同じ順序のファイル操作を試すと、新規ファイルへの書き込みと `fsync()` は成功しました。ファイルを開いたまま先頭に戻って読むと `ENOENT` が返り、2秒待っても同じでした。いったん閉じてから開くと、書いた内容を読めました。

**推測**　今回の Volumes では、新規ファイルの内容を読み取れるようになるタイミングが、Terraform が読み戻すタイミングより遅かったと考えられます。ファイルを閉じた後に読めた事実だけでは、Databricks 内部で書き込みがいつ確定したかまでは分かりません。

### 更新時は同じファイルへの再書き込みに失敗した

**実測**　既存の State を使い、入力値を `first` から `second` に変えました。Terraform は `operation not supported` を返し、更新後の State を作業ディレクトリの `errored.tfstate` に退避しました。

![Workspace Files は serial 3 で second、Volumes は serial 1 で first のまま](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9653c5305dbf98b86ecf7c4d3246f3ab244a2c3f/articles/note/2026/202612/databricks-terraform-state/images/02-update.png)

Volumes に残ったファイルを次のジョブで読み込むと、更新前の値を引き継いでしまいます。

**仕様と推測**　Databricks は、Volumes への直接追記と非連続な書き込みをサポートしていません。Terraform v1.14.7 はファイルの先頭に戻り、サイズをゼロにして State を書き直します。Python でも既存ファイルを開いたまま同じ操作を繰り返すと、2回目の書き込みで `Errno 95` が出ました。

この結果から、再書き込みが Volumes の制約に触れた可能性が高いと考えられます。初回の読み戻しエラーまで同じ制約で説明できるかは未確認です。

## ③ ローカルで State を作成し、Volumes にコピーする

Terraform が読み書きする場所をジョブの `/tmp` 配下に変えます。Volumes はジョブ間でファイルを受け渡すために使います。

初回はローカルで `apply` を実行し、完了後の State を Volumes にコピーしました。次のジョブでは、保存したファイルを新しい作業ディレクトリの `staged.tfstate` に復元し、そこを `local` バックエンドに指定しました。

復元後の `plan` は差分ゼロでした。この方式で確認した範囲は初回保存と復元までです。更新を繰り返した場合の書き戻しや、コピー途中で停止した場合の復旧は検証していません。

## ジョブの成功表示だけでは判断できない

今回の検証用ノートブックは、各方式のエラーを記録して次の試験に進む作りです。ジョブ全体が成功と表示されても、個々の `apply` が失敗したケースがあります。

運用では Terraform の終了コードを確認し、保存エラーが出たら再実行を止めます。一時ディレクトリが消える前に `errored.tfstate` をアクセス制限のある場所に保全し、保存先の State と実際のリソースを照合します。

複数のジョブが同じ State を更新する場合、コピー方式では取得から書き戻しまでを通して排他制御が必要です。Workspace Files への直接保存も、別ジョブとの同時更新は未検証です。

## 参考資料

[Databricks｜Workspace Files の概要](https://docs.databricks.com/aws/en/files/workspace)

[Databricks｜Unity Catalog Volumes のファイル操作と制約](https://docs.databricks.com/aws/en/volumes/volume-files)

[HashiCorp｜Terraform の local backend](https://developer.hashicorp.com/terraform/language/backend/local)

[Terraform v1.14.7｜State の書き込み処理](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/states/statemgr/filesystem.go#L191-L224)

[Terraform v1.14.7｜同じファイルからの読み戻し処理](https://github.com/hashicorp/terraform/blob/v1.14.7/internal/states/statemgr/filesystem.go#L283-L294)

#Databricks #Terraform #UnityCatalog #IaC #クラウド
