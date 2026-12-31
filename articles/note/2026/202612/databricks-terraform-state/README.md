# Databricks で Terraform State の保存方法を変えると、別ジョブへの引き継ぎと同時更新はどう変わるか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks の Workspace Files と Unity Catalog Volumes で Terraform State の保存、更新、障害時の復旧を検証します。

[Databricks｜Workspace Files の概要](https://docs.databricks.com/aws/en/files/workspace)

[Databricks｜Unity Catalog Volumes のファイル操作と制約](https://docs.databricks.com/aws/en/volumes/volume-files)

[HashiCorp｜Terraform の local バックエンド](https://developer.hashicorp.com/terraform/language/backend/local)

## この記事の全体像

Databricks で Terraform State の保存方法を変えると、別ジョブへの引き継ぎと同時更新の結果はどう変わるのでしょうか。Workspace Files への直接保存と Volumes へのコピーは、順番に実行すれば更新を引き継げましたが、同時に実行すると先に保存した値が消えました。Volumes への直接保存では、初回の読み戻しと更新時の再書き込みでエラーが発生しました。

![Workspace Files 直接と Volumes コピーは順次更新に成功し、同時更新で競合。Volumes 直接は保存エラー](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/01-overview.png)

同じ Volumes でも、Terraform がファイルを直接操作する場合と、書き込みを終えたファイルをコピーする場合で結果が分かれました。

## 事前準備と判定条件

Terraform は、構成に書いたリソースと管理対象の対応を State に記録します。今回は Databricks on AWS のサーバーレスジョブで Terraform CLI v1.14.7 を実行し、外部のインフラを作成せずに試せる組み込みリソース `terraform_data` を使いました。

最初に、Python から CLI を呼び出せることを確認しました。以下はノートブックで実行したコマンドをシェル形式で抜粋したものです。入力値は `databricks` です。

```sh
terraform version
terraform init -backend=false -input=false -no-color
terraform validate -no-color
terraform plan -input=false -no-color -detailed-exitcode
```

![Databricks の実行結果から初期化以降を抜粋。validate は 0、plan は 2、作成予定あり](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/02-plan.png)

`-detailed-exitcode` を付けた `plan` では、終了コード 2 は差分あり、0 は差分なし、1 はエラーです。初回の作成予定があるので、この段階では 2 が期待値です。

State の引き継ぎは、`apply` が正常に終了し、別ジョブで同じ構成の `plan` に差分が出ないことを成功条件にしました。検証用ノートブックはエラーを記録して次の試験に進むため、ジョブ全体の成功表示だけでは判定できません。

## 保存方法を変えて、別ジョブから State を読み込む

2026年12月31日（日本時間）の追加試験では、作成、更新、照合を3つのジョブに分けました。いずれも ARM64 です。サーバーレス環境のバージョンは記録していません。

初回は以下の構成で作成し、更新時に `input` を `second` に変更します。パスは検証用の例です。

```hcl
terraform {
  backend "local" {
    path = "/Workspace/Users/<user>/terraform/terraform.tfstate"
  }
}

resource "terraform_data" "probe" {
  input = "first"
}
```

### ① Workspace Files に直接保存した場合

最初の試験では、Workspace Files に保存した State を別ジョブで読み込めました。追加試験でも、3つ目のジョブで `terraform state pull` を実行すると入力値は `second` でした。State の系統を示す `lineage` とリソース ID は変わらず、更新番号の `serial` は 1 から 3 に進みました。

### ② Unity Catalog Volumes に直接保存した場合

`local` バックエンドの `path` を次のように変えました。

```hcl
path = "/Volumes/<catalog>/<schema>/<volume>/terraform.tfstate"
```

初回の `apply` は `no such file or directory` で終了しました。終了コードは 1 です。ところが、ジョブ終了後にはファイルが残り、別ジョブの `plan` は差分ゼロでした。ファイルは読み取れても、保存処理の成功条件は満たしませんでした。

当初の更新試験では、この失敗後に残った State を同じジョブで使いました。初回の失敗が影響した可能性があるため、追加試験ではローカルで正常に作成した State を Volumes にコピーし、別ジョブで直接更新しました。

この場合も `apply` は `operation not supported` で失敗しました。退避ファイル `errored.tfstate` は `second`（serial 3）、Volumes の正本は `first`（serial 1）でした。両者の `lineage` とリソース ID は一致しています。

### ③ ローカルで更新し、Volumes にコピーした場合

Terraform が読み書きする場所をジョブごとの `/tmp` 配下に変えました。次の抜粋で `dest` は作業用の `staged.tfstate`、`path` は Volumes 上の正本です。初回作成時は復元を省きます。

```python
# 更新ジョブで init の前に復元
dest.write_bytes(path.read_bytes())

# ローカルで init と apply を実行し、成功後に書き戻す
data = dest.read_bytes()
path.write_bytes(data)
log["verified"] = path.read_bytes() == data
```

コピー前後のバイト列が一致し、次のジョブでも初回と同じ `lineage` とリソース ID を確認できました。

![別ジョブで Workspace Files とコピー方式は second、serial 3、差分なし。Volumes 直接は first、serial 1、変更1件](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/03-update.png)

`second` を指定した照合ジョブで変更が1件残ったのは、Volumes を直接更新した場合だけです。

## Volumes に直接保存すると、どの操作で失敗するか

**新規ファイルの読み戻し**　Terraform のログでは、書き込み直後に最新の State を読み戻す処理で失敗していました。Python で新規ファイルに書き込むと、`fsync()` は成功しても、開いたまま先頭に戻って読むと `ENOENT` が返りました。2秒後も同じで、いったん閉じて開き直すと読めました。

今回の環境では、Terraform が読み戻す時点で新しい内容を取得できなかったと考えられます。Databricks 内部で書き込みがいつ確定したかは未確認です。

**既存ファイルの再書き込み**　Terraform v1.14.7 は先頭に戻り、ファイルサイズをゼロにして State を書き直します。Python でも既存ファイルを開いたまま同様の操作を繰り返しました。1回目は `fsync()` 後に新しい値を読めましたが、2回目の書き込みは `Errno 95` で失敗し、閉じる処理でもエラーが出ました。開き直すと古い値が残っていました。別の試験で1回だけ書いて閉じた場合は、新しい値が残りました。

Databricks は Volumes への直接追記と非連続な書き込みをサポートしていません。再書き込みがこの制約に触れた可能性があります。ただし、公式資料はファイルを空にしてから書き直す操作を個別に説明しておらず、初回の読み戻しエラーも同じ原因かは分かりません。

## 復元先の指定を変えると、init 後に何が残るか

コピー方式の最初の復元では `JSONDecodeError` が出ました。作業ディレクトリ直下の `terraform.tfstate` から別名の `staged.tfstate` に変えると成功したため、ファイル名とパスの指定を分けて確認しました。

更新後の同じ838バイトの State を、条件ごとに新しい作業ディレクトリへ復元しました。以下はファイル名とバックエンド設定を切り替える処理の要点です。このパス比較と後述の別パスへのコピー失敗試験は、先の3ジョブとは別のジョブで実行しました。CPU は未記録です。

```python
for name in ("absolute", "relative", "staged", "default"):
    wd = work / name
    wd.mkdir()
    p = wd / ("staged.tfstate" if name == "staged" else "terraform.tfstate")
    p.write_bytes(seed)
    # default は backend の指定を省略
    if name != "default":
        backend_path = p.name if name == "relative" else str(p)
```

![Databricks の実行結果。absolute だけ init 後のサイズと state pull の出力長が0。ほかの3条件は838バイトを保持](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/04-paths.png)

各条件の配列の先頭3項目は、復元時のバイト数、`init` の終了コード、`init` 後のバイト数です。`copy_error` は後述の別試験です。

![作業ディレクトリ直下の terraform.tfstate を絶対パスで指定した場合だけ0バイト。相対パス、設定省略、別名の絶対パスでは838バイト](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/05-init.png)

**4条件とも `init` の終了コードは 0 でした。** 絶対パスで既定名を指定した場合は、`state pull` も終了コード 0 で出力が空でした。空の出力を JSON として解析すれば、最初のエラーを説明できます。更新前の836バイトの State でも、同じ絶対パス指定で2回とも0バイトになりました。

Terraform v1.14.7 の初期化処理は移行元と移行先のパスを比較し、重複がないと判定すると古い State を消去します。既定名を絶対パスで指定した条件では旧 State を削除するログが、相対パスでは同じ保存先と判定して削除を省くログが出ました。同じファイルを指すパスの表記の違いが結果に影響したと考えられます。

この条件で復元する際は原本を残し、作業用のファイルには別名を使います。`init` の後に期待した State が読めなければ、`apply` に進みません。

## 同じジョブ内と別ジョブでロックの効き方を比較する

ここからは ARM64 のサーバーレスジョブで、各方式につき1組ずつ競合させました。ジョブ A は待機用のリソースを追加し、`apply` 中に `local-exec` で待機します。

### 同じジョブ内の別プロセスから plan を実行する場合

```sh
terraform plan -input=false -lock-timeout=0s -no-color
```

A と同じ作業先を指定したところ、3方式とも `Error acquiring the state lock` で拒否されました。

### 別ジョブから apply を実行する場合

A が待機中に独立したジョブ B から以下のコマンドを実行し、B が処理を終えた後に A の待機を解除しました。同じリソースに A は `a`、B は `b` を指定しています。

```sh
terraform apply -auto-approve -input=false -lock-timeout=0s -no-color
```

![同じジョブ内の plan はロックエラー。Workspace Files 直接と Volumes コピーでは、別ジョブ B が先に保存した b を A の a が上書き](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/06-lock.png)

Workspace Files への直接保存と Volumes へのコピーでは、**A と B の終了コードは両方とも 0** でした。B の完了時は `b`（serial 3）、A の完了後に別ジョブで読み直すと `a`（serial 4）でした。番号が進んでも、B の変更を取り込んだことにはなりません。

Terraform の `local` バックエンドは OS の機能でファイルをロックします。コピー方式では、各ジョブが自分の `/tmp` にあるファイルをロックします。A と B はそれぞれ相手の更新を含まない State を使い、ロックの対象外である Volumes 上の正本へ書き戻しました。

Volumes への直接保存では、B も書き込みまで進みましたが、両ジョブとも `operation not supported` で失敗しました。正本は `old` のままで、ロックによる拒否は確認できませんでした。

同一ジョブ内では `plan`、別ジョブでは `apply` を使った試験です。実行環境を変えた場合の挙動や再現率は分かりません。今回の構成で同じ State を共有するなら、手動実行を含め、取得前から書き戻し後の照合まで更新処理を1つに限定します。

## 書き込みに失敗した場所によって何が残るか

### 正本とは別のパスにコピーした場合

ローカルで入力値を `third` に更新し、Volumes の存在しない親ディレクトリへコピーすると失敗しました。Terraform の処理は成功していたため、`errored.tfstate` はありませんでした。正本は書き込み対象外で、値は `second` のままです。同じ Volume に作業用の State を別名で退避し、バイト列の一致を確認しました。

### 正本の上書きを416バイトで止めた場合

更新前の `old` と更新後の `new` はどちらも832バイトです。両方の完全版を別名で保管し、正本には `old` を置きました。Workspace Files と Volumes で、Python の子プロセスを強制終了する場合と、途中で閉じる場合を各1回試しました。

```python
with open(p, "wb", buffering=0) as f:
    n = f.write(data[:len(data) // 2])
    os.fsync(f.fileno())
    print(n, flush=True)
    if kind == "kill":
        os.kill(os.getpid(), signal.SIGKILL)
```

![Databricks の実行結果。両保存先で kill は終了コード -9、close は 0。全件で416バイトの不完全な State が残った](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/07-fault.png)

`ws` は Workspace Files、`vol` は Volumes です。子プロセスが正常終了した `close` でも、残った JSON は不完全でした。

別ジョブで確認すると4件とも `new` の先頭半分に一致しました。破損ファイルを別名で保全し、更新前と更新後の完全版を順に戻して、`new` の構成で `plan` を実行しました。Volumes はローカルにコピーして確認しています。

![旧版を戻すと plan は終了コード 2。新版を戻すと終了コード 0 で別ジョブでも差分なし](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/89e1b37eab0c8f64dfbaa94c32053b4a4c9e1794/articles/note/2026/202612/databricks-terraform-state/images/08-recovery.png)

4件とも事前に保管した更新後の完全版を使って復旧し、別ジョブでも `new`（serial 3）を確認しました。ジョブ全体の停止やストレージ障害は再現していません。

### Terraform の書き込みを4,096バイトに制限した場合

Workspace Files への直接保存で、Terraform を起動する子プロセスだけに1ファイルあたりのサイズ上限を設けました。制限を設定してから、同じプロセスで Terraform を実行します。

```python
resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))
os.execv(sys.argv[1], sys.argv[1:])
```

入力値を8,000文字に増やすと、`apply` は終了コード 1 で失敗しました。同じ制限が `/tmp` の退避先にもかかるため、正本と `errored.tfstate` はどちらも4,096バイトで途切れました。

**バックアップからの復旧**　`.backup` は更新前の832バイトの State と完全に一致しました。別ジョブで破損した正本を保全してバックアップを戻すと、`plan` は差分ありでした。外部リソースを変更しない `terraform_data` に限って上限なしで再適用したところ、16,826バイト、serial 3 となり、同じジョブでの差分はゼロになりました。

**標準エラー出力からの取り出し**　同じ上限を設けた別試験では、子プロセスの標準エラー出力から更新後の State を取り出せました。`lineage`、リソース ID、入力値を確認し、同じジョブの別ディレクトリで読み込むと差分はゼロでした。正本への書き戻しと保存済みのジョブログからの復元は未検証です。常に完全な State が出力される保証もありません。

## 障害後に apply を再実行する前に

今回の試験では、ジョブが正常に終了しても、正本に古い値や不完全な JSON が残る場合がありました。障害時には自動再試行と他の書き込みを止め、正本、作業用コピー、バックアップ、退避ファイルを別々に保全します。State や標準エラー出力には機密値が含まれ得るため、通常の保存先、退避先、ログの閲覧権限を必要最小限に絞ります。

実際のインフラでは、State の保存に失敗する前にリソースの変更が完了している可能性があります。旧版を戻してすぐに再実行すると、作成済みのリソースを再作成しかねません。JSON として読めることを確認したうえで、`lineage`、リソース ID、実リソースの状態と `plan` の差分を照合してから、どの版を使うか判断します。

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
