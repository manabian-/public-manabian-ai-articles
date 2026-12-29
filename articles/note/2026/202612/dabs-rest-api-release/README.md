# Databricks の DABs で未対応のリソースをリリースする方法　Notebook から REST API を呼び出す

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

## この記事の全体像

Databricks の DABs で直接定義できない Domain や Page も、`bundle deploy` と一緒にリリースできます。`job_runs` で Job を起動し、Notebook から REST API を呼び出す構成です。下書きの作成から、同じ ID のまま説明や本文を更新し、再適用で変更がないことを確認するまでを紹介します。

![bundle deploy から job_runs で Job を起動し、Notebook が REST API で適用して GET で確認する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/58e5779876bb212eb8446358f1022723eebc5138/articles/note/2026/202612/dabs-rest-api-release/images/01-overview.png)

図1　DABs のデプロイに Notebook の実行を組み込む流れ

Domain と Page は、今回の Notebook で仕組みを試すために選んだ題材です。**対象リソースを DABs が正式にサポートしたら、標準のリソース定義に移行することをおすすめします。**

## まず、DABs で直接定義できるかを確認する

Databricks の Declarative Automation Bundles（DABs）で管理できるリソースは、利用する CLI のスキーマで確認できます。

```bash
databricks bundle schema
```

AWS Databricks で検証に使った CLI v1.33.0 では、`resources` に `jobs` と `job_runs` がありました。一方、タグポリシー、Domain、Knowledge Page を直接定義する項目はありませんでした。

そこで、Job とその実行を DABs に定義し、残る3種類の作成や更新を Notebook に任せました。ここでのリリースは、検証環境に設定を反映するところまでです。Domain と Page は下書きのままにしています。

## 1. デプロイ時に実行する Job を YAML に書く

バンドルのルートに `databricks.yml`、その下の `src` に Python Notebook の `reconcile.py` を置きます。次は検証に使った YAML の名前と設定値を例示用に変えたものです。

```yaml
bundle:
  name: dabs_rest_example_a
  engine: direct
  databricks_cli_version: '>= 1.33.0'

targets:
  lab:
    default: true

variables:
  description:
    default: "Sales domain"
  body:
    default: "Sales metrics"
  revision:
    default: "1"

resources:
  jobs:
    reconcile:
      name: "[dabs-rest-example_a] reconcile"
      max_concurrent_runs: 1
      timeout_seconds: 600
      parameters:
        - name: mode
          default: plan
        - name: description
          default: ${var.description}
        - name: body
          default: ${var.body}
        - name: revision
          default: ${var.revision}
      tasks:
        - task_key: rest
          max_retries: 0
          disable_auto_optimization: true
          notebook_task:
            notebook_path: ./src/reconcile.py
  job_runs:
    apply_rest:
      job_id: ${resources.jobs.reconcile.id}
      job_parameters:
        mode: apply
        revision: ${var.revision}
        description: ${var.description}
        body: ${var.body}
```

ポイントは末尾の `job_runs` です。`job_id` で上に定義した Job を参照し、`job_parameters` で反映したい値を渡します。Job 単体の既定値は確認用の `plan`、デプロイから実行するときは書き込み用の `apply` にしました。どちらもこの Notebook で定義した動作です。

実行には Serverless Job を使いました。実行主体には、タグ作成、Domain 管理、Page の作成と更新、台帳を置く Workspace ディレクトリの読み書きに必要な権限を付与します。Domain とタグはアカウント単位なので、環境ごとにタグ名や台帳の保存先も分けます。

## 2. Notebook でパラメーターを受け取り、REST API を呼び出す

Job のパラメーターは `dbutils.widgets.get` で受け取れます。認証には Job の実行環境で初期化した `WorkspaceClient` を使います。YAML にトークンを埋め込む必要はありません。以下の Python は処理の要点を抜き出した例です。

```python
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
mode = dbutils.widgets.get("mode")
description = dbutils.widgets.get("description")
body = dbutils.widgets.get("body")

def rest(method, path, body=None, **query):
    return w.api_client.do(
        method, "/api/" + path, body=body, query=query
    )
```

初回は、タグポリシー、Domain、Page の順に作ります。Domain の作成にはタグキーが必要で、Page の作成には親 Domain のリソース名が必要だからです。

例えば、タグを準備した後の作成リクエストは次の形です。`tag` は作成済みのタグキー、`title` はページ名です。実装では `apply` で新規作成と判定した対象にだけ POST し、各応答の `name` をその都度記録します。

```python
domain = rest("POST", "2.0/domains", {
    "tag_key": tag,
    "description": description,
    "draft": True,
})
page = rest("POST", "2.0/knowledge/pages", {
    "domain": domain["name"],
    "display_name": title,
    "state": "DRAFT",
    "body": body,
})
```

記録先は、バンドルの同期先から外した Workspace ファイルです。次回からは、ここに保存した ID を含むリソース名で対象を取得できます。作成予定も POST の前に記録し、作成済みか判断できない場合は自動で再送しない設計にしました。

## 3. 変更がある項目だけを更新する

例えば Page の本文を更新するときは、保存した `page_name` を使って GET します。親 Domain、タイトル、下書き状態を照合してから、本文に差がある場合だけ PATCH します。

```python
path = "2.0/knowledge/" + page_name
current = rest("GET", path)
if (current["domain"], current["display_name"], current["state"]) != (
    domain_name, title, "DRAFT"
):
    raise ValueError("Unexpected page")

if mode == "apply" and current.get("body") != body:
    rest("PATCH", path, {"name": page_name, "body": body},
         update_mask="body")
```

更新後は GET で値を読み戻します。Domain で更新するのは説明、Page では本文だけです。別の種類のリソースに応用するときは、識別子、更新可能な項目、更新後に照合する値を API ごとに決めます。

## 4. デプロイして、REST API 側の反映を確認する

Notebook を含むバンドルを用意し、認証先を確認してから次の順に実行します。最後のコマンドで Job が起動し、実際に書き込みが行われます。

```bash
databricks bundle validate -t lab
databricks bundle plan -t lab
databricks bundle deploy -t lab
```

次のリリースでは YAML の `description` と `body` を変更して再デプロイしました。Job に渡すパラメーターが変わると新しい Run が起動し、既存の Domain と Page を同じ ID のまま更新できました。

![初回は Domain と Page を作成し、更新時は ID を維持。再度 apply すると両方とも変更なし](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/58e5779876bb212eb8446358f1022723eebc5138/articles/note/2026/202612/dabs-rest-api-release/images/02-apply.png)

図2　初回作成、設定変更、Job の再実行で確認した結果

ここで区別したいのは、**同じ定義を再デプロイすることと、Job をもう一度実行すること**です。正常に適用した直後に同じ定義でデプロイすると、結果は `2 unchanged` で、新しい Run は起動しませんでした。

そこで、デプロイ済みの Job を直接実行して、REST API 側に差分があるかを調べました。1行目は確認のみ、2行目は差分を反映するコマンドです。

```bash
databricks bundle run -t lab reconcile --params mode=plan
databricks bundle run -t lab reconcile --params mode=apply
```

検証では Job の実行時だけ本文を別の値に変えました。`bundle plan` の結果は引き続き `2 unchanged` でしたが、保存済みの設定で `mode=apply` を実行すると、Page の本文だけが元に戻りました。さらにもう一度実行すると、3種類とも変更なし（`noop`）でした。

ローカルの YAML を書き換えただけの段階では、デプロイ済みの Job は以前の既定値を使います。変更予定の値で事前確認したい場合は、次のように明示します。

```bash
databricks bundle run -t lab reconcile --params 'mode=plan,description=Example description,body=Example definition'
```

## DABs が対応したら標準のリソース定義へ移す

この方法では、ID の保存、差分判定、更新後の確認を Notebook 側で実装し、保守する必要があります。REST API で作った資産は DABs の直接の管理対象に含まれないため、削除の扱いも別途決めておきます。

新しいリソースを追加する際は、まず利用する CLI のスキーマと公式資料を確認します。標準で定義できるものは最初から DABs に任せ、未対応の部分だけを Notebook で補います。後から正式対応した場合は、既存 ID を引き継ぐ方法を確認し、同じ資産を両方から更新しないように切り替えます。

## 参考資料

[Databricks 公式ドキュメント「Bundle resources」job_run](https://docs.databricks.com/aws/en/dev-tools/bundles/resources#job_run)

[Databricks REST API「Domain」](https://docs.databricks.com/api/domains/v1/domain)

[Databricks REST API「Create a page」](https://docs.databricks.com/api/knowledge/v1/create-page)

#Databricks #DABs #RESTAPI #Notebook #データエンジニアリング
