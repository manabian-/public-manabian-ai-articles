# Codex Cloud から Power BI Desktop を使わずに売上レポートを作成　HTTP 202 の後に失敗した原因と対処

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。manabian が共有した Power BI サービスの画面と、Codex Cloud の実行記録をもとにしています。

本記事では、Microsoft Fabric REST API でモデルとレポートを作成し、Power BI REST API で集計結果と接続先を確認できるかを検証します。

[Fabric REST API でセマンティックモデルを作成する](https://learn.microsoft.com/en-us/rest/api/fabric/semanticmodel/items/create-semantic-model)

[Fabric REST API でレポートを作成する](https://learn.microsoft.com/en-us/rest/api/fabric/report/items/create-report)

## この記事の全体像

Power BI Desktop を使わず、Codex Cloud から売上レポートを作れるでしょうか。今回は架空の売上データ144件を使い、REST API でセマンティックモデルとレポートを作成できました。初回は HTTP 202 が返った後に処理が失敗し、接続定義を補って再実行すると、Power BI サービスの画面にカード4枚とグラフ3点が表示されました。

![認証、モデル作成、接続情報の不足による失敗、5項目の追加、画面確認の順に進んだ検証](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d49b96009d141f4346b303714d578f42141ddf03/articles/note/2027/202701/codex-powerbi/images/01-overview.png)
初回も再実行も HTTP 202 でした。違いが分かったのは、受け付け済みの処理を追跡したときです。

## まず読み取りだけで接続を確かめる

最初の依頼は、ワークスペースの一覧を取得するところまででした。Codex Cloud に Azure CLI 2.94.1 をインストールし、次のコマンドを実行しました。

```bash
az login --use-device-code --allow-no-subscriptions
```

利用者がブラウザーで Microsoft にサインインすると、未認証時に 401 を返した Fabric と 403 を返した Power BI の両方で、一覧取得が 200 になりました。未認証時の 403 だけでは、利用者の権限不足とは判断できません。

Fabric では個人用を含む2件、Power BI では共有の1件が返りました。両方に出てくるワークスペースの ID が一致したので、ここを作成先に選びました。件数の差は今回のアカウントでの結果です。

一覧取得で確認できたのは、ワークスペースを参照できることまでです。モデルとレポートの作成には、対象ワークスペースで共同作成者（Contributor）以上の権限が必要です。

DAX を API から実行するには、テナント設定の「Dataset Execute Queries REST API」が有効で、実行者がワークスペースにアクセスでき、モデルに対する読み取り権限とビルド権限を持っている必要があります。

## 144件の売上をモデルに読み込む

サンプル作成の依頼を受け、新しいモデルとレポートを作ってよいことを確認してから、書き込みに進みました。既存の項目は変更していません。

モデルには、カフェの売上を月・商品・地域の組み合わせごとに1行ずつ入れました。2025年の12か月に、コーヒー・紅茶・焼き菓子の3商品と4地域を掛けると144行です。例えば1月の関東のコーヒーは売上288,000円、目標315,000円です。この行は後で画面上でも照合できました。

Python で生成した架空データを Power Query の `#table` としてモデル定義に組み込みました。Fabric でモデルを作成し、Power BI でデータ更新が `Completed` になった後、次の DAX を実行しました。

```dax
EVALUATE
ROW(
    "Rows", COUNTROWS(Sales),
    "Sales", [売上額],
    "Target", [売上目標],
    "Margin", [粗利額],
    "Ratio", [達成率]
)
```

行数は144、売上額は36,387,500円でした。レポートを作る前にモデル単体で集計できたので、後の失敗を調べるときには、レポート側のエラーに絞って調査できました。

## HTTP 202 の後でレポート作成が失敗した理由

初回は、レポートの接続先を指定する `definition.pbir` の `datasetReference.byConnection` に、モデル ID を含む `connectionString` だけを設定しました。

作成要求への応答は `202 Accepted` でした。そこで応答ヘッダーの `x-ms-operation-id` を使って処理状況を問い合わせると、照会自体は HTTP 200 でも、本文の `status` は `Failed` でした。

エラーコードは `Workload_FailedToParseFile` です。サービスが読み込めなかったファイルは `definition.pbir` で、メッセージには不足しているプロパティが5つ並んでいました。

次は、再実行時に使った Python の接続定義の抜粋です。`mid` には作成済みモデルの ID が入ります。

```python
{
    "connectionString": "semanticmodelid=" + mid,
    "pbiServiceModelId": None,
    "pbiModelVirtualServerName": "sobe_wowvirtualserver",
    "pbiModelDatabaseName": mid,
    "name": "EntityDataSource",
    "connectionType": "pbiServiceXmlaStyleLive"
}
```

この定義で再実行すると、処理結果が `Succeeded` に変わりました。作成されたレポートから接続先の ID を取得し、先ほど集計したモデルの ID と一致することも確認しました。5項目はまとめて追加したため、個別に省略できるかは検証していません。

では、いつでもこの5項目を追加すればよいのでしょうか。ここは `definition.pbir` の `$schema` が指す公開スキーマによって変わります。

`definitionProperties` の 1.0.0 では、`byConnection` に上の6項目が必要です。2.0.0 では `connectionString` だけを指定し、残りの5項目を加えるとスキーマに適合しません。どちらも Microsoft の例では `version` が `4.0` なので、この値だけでは区別できません。

今回のエラーで示された不足項目は 1.0.0 の必須項目と一致します。ただし、初回と再実行時にサービスがどの版を適用したかは確認できていません。

## 画面で見えた100行と、売上額の「36M」

共有された3枚の画面では、モデルビューに Sales テーブルとメジャーがあり、DAX クエリビューには6列100行の結果が表示されています。ここで実行されたのは `TOPN(100, 'Sales')` です。全件を数えた先ほどの `COUNTROWS` とは、見ている件数が違います。

レポート画面には、月別の売上と目標を比べる折れ線グラフと、商品別・地域別の横棒グラフが表示されました。年間では目標を上回っていますが、8月の売上は目標線を下回っています。

![売上額36,387,500円、目標34,344,000円、達成率約105.9501%、粗利額12,366,388円と画面の表示を比較](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d49b96009d141f4346b303714d578f42141ddf03/articles/note/2027/202701/codex-powerbi/images/02-values.png)
カードの M は百万単位です。表示上の36Mと34Mから計算すると、達成率にずれが出ます。

36を34で割ると約105.9%です。一方、メジャー `DIVIDE([売上額],[売上目標])` は丸める前の金額で計算するため、小数第1位まで表示すると画面どおりの106.0%になります。

## 自動化できた範囲

今回、Codex Cloud は MCP サーバーや Power BI の画面操作を使わずに、モデルの作成、データ更新、レポートの作成、接続先の照合まで実行しました。利用者はデバイスコード認証と、完成した画面の確認を担当しました。

同じ処理を自動化するなら、作成要求が 202 を返した時点で成功とすると、今回の初回の失敗を見落とします。処理状態が `Succeeded` になったことと、レポートが意図したモデルを参照していることを別々に確認するのがポイントです。無人での認証や外部データソースの定期更新は試していません。

## 配布コードで試す場合

[GitHub のサンプルコード](https://github.com/manabian-/public-manabian-ai-articles/tree/main/articles/note/2027/202701/codex-powerbi)は、検証後に配布用に組み直したものです。レポートの接続定義には 1.0.0 の `$schema` と6項目を指定しました。この配布版は Power BI の実環境では未実行です。

Python 3、requests、Azure CLI を用意し、上のコマンドでサインインします。手元の端末で `python3 01_check.py --show-ids` を実行し、テナント ID と、両方の一覧で一致する検証用ワークスペースの ID を確認します。それぞれ環境変数 `TENANT_ID` と `WORKSPACE_ID` に設定します。

`python3 02_create_sample.py` を実行し、作成先を確認して `CREATE` と入力すると、モデルの作成・更新に進みます。行数と集計値が一致するとレポートを作成します。途中で失敗しても作成済みの項目は残ります。操作 ID、モデル ID、更新要求 ID、エラーコードは手元に控えてください。配布版はエラーメッセージの全文を出力しないため、本文で紹介した不足項目の一覧は表示されません。

## レポート作成だけをやり直すには

配布版は、更新要求の応答ヘッダーにある `x-ms-request-id` と、更新履歴の `requestId` が一致した行を調べます。対応する行を確認できない場合は、更新が完了していても処理を止めます。

モデルのデータ更新に失敗した場合は、Power BI の更新履歴で対象の要求を確認します。原因を解消して更新が完了するまで、レポート作成には進みません。`--resume-model` はデータ更新をやり直す機能を持ちません。

Fabric の作成要求が 202 を返した後に時間切れになった場合は、操作 ID を使って `GET https://api.fabric.microsoft.com/v1/operations/{operationId}` で最終状態を確認します。`Retry-After` が返ったら、その秒数を待ってから照会します。通信が途切れて操作 ID が分からない場合は、対象ワークスペースの項目一覧も確認します。結果が確定するまでは作成要求を再送しません。

モデルの更新まで完了し、レポート作成が `Failed` で終わった場合は、上と同じ操作 ID の照会で、応答のエラーコードとメッセージを手元で確認し、原因を解消します。応答には環境固有の情報が含まれることがあるため、そのまま公開しないでください。同名のレポートが残っていないことを確かめてから、`python3 02_create_sample.py --resume-model MODEL_ID` の `MODEL_ID` を作成済みのモデル ID に置き換えて実行します。モデルの名前と DAX の集計値を照合し、既存モデルを更新せずにレポートだけを作成します。

## 参考資料

[Fabric REST API でセマンティックモデルを作成する](https://learn.microsoft.com/en-us/rest/api/fabric/semanticmodel/items/create-semantic-model)

[Fabric REST API でレポートを作成する](https://learn.microsoft.com/en-us/rest/api/fabric/report/items/create-report)

[Power BI REST API で DAX クエリを実行する](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/execute-queries-in-group)

[Fabric REST API の非同期処理を追跡する](https://learn.microsoft.com/en-us/rest/api/fabric/articles/long-running-operation)

[Microsoft の definition.pbir の接続定義例](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report)

[definitionProperties 1.0.0 の JSON スキーマ](https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/1.0.0/schema.json)

[definitionProperties 2.0.0 の JSON スキーマ](https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json)

## プロンプト① 初回の接続検証（読み取り専用）

以下は最初に送った読み取り専用の依頼です。サンプルレポートの作成は、接続確認が終わってから別途依頼しました。

```text
Codex Cloud から Power BI Service に接続してください。

# 目的
Fabric REST API および Power BI REST API の
接続確認を実施する。

# 認証方式
Azure CLI のデバイスコード認証を使用する。

# 実施手順
1. Azure CLI のインストール状況を確認する。
2. 未インストールの場合はインストールする。
3. Microsoft Entra ID と各APIへの疎通を確認する。
4. 以下のコマンドで認証を開始する。

az login --use-device-code --allow-no-subscriptions

5. 認証が必要になったら私に操作を依頼する。
6. 認証完了後にテナント情報を確認する。
7. Fabric REST API でワークスペース一覧を取得する。
8. Power BI REST API でワークスペース一覧を取得する。
9. 取得結果を表形式で表示する。

# 制約事項
- 読み取り操作のみ実施する。
- レポートを作成、更新、削除しない。
- セマンティックモデルを変更しない。
- MCP サーバーを使用しない。
- Power BI のブラウザー画面操作を行わない。
- アクセストークンや認証情報を出力しない。
- 認証情報をリポジトリに保存しない。

# エラー発生時
ネットワーク、認証、権限のどこに問題があるか
切り分けて報告する。
```

## プロンプト② 検証を続けるための環境セットアップ

次は、接続確認後も同じ環境で開発を続けるための依頼例です。誤って既存の項目を変更しないよう、元の依頼文から操作範囲を絞りました。この手順全体の動作は未検証です。冒頭の `$cloud-environment-onboarding:setup` は、このスキルが使える環境を想定しています。

この依頼では一時リソースを作成・更新・削除します。プロンプトの指示だけではアカウントの権限は制限されません。検証専用のサンドボックスを選んでください。売上レポートの作成はこの依頼に含めていません。

配布コードだけを試す場合、プロンプト②は不要です。②の終了時には専用の認証情報を片付けるため、その後に配布コードを使う場合は、requests をインストールした Python 環境を有効にして、Azure CLI で再度サインインしてください。

このプロンプトで指定する環境変数と配布コードの変数名は異なります。配布コードを実行するときは、`AZURE_TENANT_ID` の値を `TENANT_ID` に、両 API で一致を確認したワークスペースの ID を `WORKSPACE_ID` に設定してください。

```text
$cloud-environment-onboarding:setup を使用して、
Power BI Service および Microsoft Fabric の
開発・検証用 Codex Cloud 環境をセットアップしてください。

# 目的

Codex Cloud から Python と REST API を使用して、
Power BI Service および Microsoft Fabric の
開発・検証・自動化を実施できる環境を構築する。

対象はサンドボックス環境である。
読み取り専用に限定せず、リソースの作成、更新、
削除を含む操作が可能な環境を構築する。

今回は環境構築と接続・操作権限の検証を実施する。
業務用レポートの作成は不要とする。

# 1. 実行環境のセットアップ

以下のツールのインストール状況を確認し、
不足している場合はインストールする。

- Python 3.12
- pip
- uv
- Git
- curl
- jq
- Azure CLI
- PowerShell 7
- Node.js
- npm

リポジトリ外に専用の Python 仮想環境を作成する。

# 2. Python ライブラリのインストール

以下のライブラリをインストールする。

## 認証・API
- azure-cli
- azure-identity
- msal
- requests
- httpx

## データ処理
- pandas
- numpy
- pyarrow
- openpyxl

## ファイル・定義管理
- jsonschema
- pydantic
- python-dotenv
- PyYAML

## 分析・可視化
- matplotlib
- seaborn
- plotly
- tabulate

## 開発・検証
- pytest
- ruff
- jupyter
- ipykernel

依存関係の競合がある場合は、
Azure CLI と開発用 Python 環境を分離する。

# 3. Power BI・Fabric 関連ツール

以下について、Linux 環境での利用可否を確認し、
利用可能であればインストールする。

- Microsoft Fabric CLI
- MicrosoftPowerBIMgmt
- Fabric REST API 関連ライブラリ
- Power BI REST API 関連ライブラリ

互換性に問題がある場合は、
Python による REST API の直接実行を優先する。

# 4. ネットワーク設定

以下の接続先への HTTPS 通信を確認する。

## Microsoft 認証
- login.microsoftonline.com
- microsoft.com
- management.azure.com
- graph.microsoft.com

## Power BI・Fabric
- api.fabric.microsoft.com
- api.powerbi.com
- app.powerbi.com
- app.fabric.microsoft.com
- analysis.windows.net
- *.analysis.windows.net
- *.fabric.microsoft.com
- *.powerbi.com

## 開発・ドキュメント
- developer.microsoft.com
- learn.microsoft.com
- packages.microsoft.com
- pypi.org
- files.pythonhosted.org
- github.com
- raw.githubusercontent.com
- registry.npmjs.org
- powershellgallery.com

必要なネットワーク設定を整理し、
再利用可能なクラウド環境設定に反映する。

# 5. Microsoft Entra ID 認証

今回のタスク専用に、リポジトリ外の一時ディレクトリを
本人だけが読み書きできる権限で作成する。
AZURE_CONFIG_DIR をそこに設定し、以降の Azure CLI と
Python の子プロセスで同じ設定を使う。
既存の認証キャッシュをコピーしたり変更したりしない。
Azure CLI のデバイスコード認証を使用する。

以下のコマンドを実行する。

az login --use-device-code --allow-no-subscriptions

認証が必要になったら、
認証用URLと入力用コードを提示し、
私にサインイン操作を依頼する。

認証完了後にテナント情報を確認する。

以下のリソースに対する
アクセストークンの取得可否を確認する。

- https://api.fabric.microsoft.com
- https://analysis.windows.net/powerbi/api
- https://management.azure.com/

アクセストークンはプログラム内部でのみ使用する。

# 6. REST API の接続確認

以下のAPIへの接続を確認する。

## Fabric REST API

GET https://api.fabric.microsoft.com/v1/workspaces

## Power BI REST API

GET https://api.powerbi.com/v1.0/myorg/groups

両方のAPIからワークスペース一覧を取得し、
表形式で表示する。

ページネーションにも対応する。

# 7. 開発・検証用ワークスペースの設定

検証対象のワークスペースを私に選択させる。

選択したワークスペースを、
今後の開発・検証の既定の対象とする。

以下の項目について操作可否を確認する。

- ワークスペース
- セマンティックモデル
- レポート
- ダッシュボード
- データフロー
- Lakehouse
- Warehouse
- Notebook
- Data Pipeline

利用可能なライセンス、容量、権限に応じて
操作できる範囲を整理する。

# 8. 書き込み権限の検証

対象はサンドボックス環境のため、
読み取り操作だけでなく書き込み操作も許可する。

可能な範囲で一時的な検証用リソースを使用し、
以下の操作を実際に確認する。

- Create
- Read
- Update
- Delete

検証用リソースには codex_test_ という
接頭辞を付ける。

作成に成功した時点で、ワークスペース ID、
リソースの種類と ID を今回の作業記録に残す。
更新・削除の直前に、対象の3項目すべてを記録と照合する。
名前や接頭辞だけで対象を決めない。

検証後は、照合できた今回の一時リソースだけを削除し、
削除結果を確認する。ID が不明な場合や照合できない場合は、
変更・削除を行わず、未確認の項目として報告する。

今回はレポートの作成は実施しない。

すべてのリソース種別でCRUD操作を
実施する必要はない。

実際に検証した操作と、
権限情報から推定した操作を区別して報告する。

# 9. 今後の開発に必要な機能

今後、以下の作業を実施できるように
開発環境と共通処理を準備する。

- Fabric REST API の実行
- Power BI REST API の実行
- セマンティックモデルの作成・変更・削除
- DAX クエリの実行
- DAX メジャーの作成・変更
- Power Query M の定義
- TMDL の生成・編集
- model.bim の生成・編集
- PBIR の生成・編集
- PBIP の生成・編集
- レポートの作成・変更・削除
- データ更新の実行
- リソース定義の取得
- JSON Schema の検証
- 非同期処理のステータス確認
- API エラーの解析
- Git によるバージョン管理

# 10. 共通 Python モジュールの準備

リポジトリ外に再利用可能な
共通 Python モジュールを作成する。

以下の機能を用意する。

- Azure CLI を利用したトークン取得
- Fabric REST API クライアント
- Power BI REST API クライアント
- GET、POST、PUT、PATCH、DELETE の実行
- ページネーション
- HTTP 202 の非同期処理の追跡
- HTTP 429 の Retry-After 対応
- タイムアウト処理
- エラーハンドリング
- JSON の読み書き
- Base64 のエンコード・デコード
- JSON Schema の検証

共通処理は実際にテストする。

# 11. 再利用可能な Codex Cloud 環境の構築

今回構築した環境を今後のタスクでも
再利用できるようにする。

クラウド環境の設定ドラフトに、
以下の内容を保存する。

## install_script

- 必要なシステムツールのインストール
- Python 仮想環境の作成
- Azure CLI のインストール
- 各種ライブラリのインストール
- Power BI・Fabric 関連ツールのインストール
- 認証情報を含まない共通モジュールのソースを
  install_script から再生成し、インポートを確認
- 依存関係の確認

複数回実行しても問題が発生しないようにする。

## start_skill

- 開発環境の初期化
- 仮想環境の有効化
- Azure CLI の認証状態確認
- 必要に応じたデバイスコード認証
- テナントとワークスペースの確認
- REST API の使用方法
- 共通 Python モジュールの使用方法
- サンドボックス環境での操作方針
- エラー発生時の対処方法

## 環境変数

必要に応じて以下の環境変数を利用する。

- AZURE_TENANT_ID
- FABRIC_WORKSPACE_ID
- POWERBI_WORKSPACE_ID

設定ドラフトには再現に必要な手順と設定だけを保存する。
認証情報、アクセストークン、一時ディレクトリの内容や
認証済みの実行環境は保存しない。
保存後の動作確認は新しい環境で行い、利用者の認証が
引き継がれていないことを確認する。

# 12. 動作検証

以下を実際に検証する。

- 各種ツールの起動
- Python ライブラリのインポート
- Azure CLI の認証
- Fabric REST API の接続
- Power BI REST API の接続
- ワークスペース一覧の取得
- ワークスペース内のアイテム一覧の取得
- 一時リソースの作成
- 一時リソースの更新
- 一時リソースの削除
- 共通 Python モジュールの動作
- セットアップの再実行

# 13. 操作方針

対象は開発・検証専用のサンドボックス環境である。

この依頼で確認なしに作成できるのは、選択した検証用
ワークスペース内の一時リソースだけとする。
更新・削除は第8節の照合に成功したものだけに限る。
既存の項目や別のタスクで作成した項目は変更・削除しない。
この許可を次回のタスクに引き継がない。

ただし、以下は事前確認を必要とする。

- 新たな有料契約や容量の購入
- テナント全体の設定変更
- ユーザーやグループの権限変更
- サンドボックス外のリソース操作
- ワークスペース自体の削除

# 14. セキュリティ

- アクセストークンを出力しない。
- パスワードを要求しない。
- 認証情報をソースコードに埋め込まない。
- 認証情報をGitに保存しない。
- 認証キャッシュを環境のスナップショットに含めない。
- 終了時は失敗・中断時も含め、今回専用の認証ディレクトリ
  だけを片付け、残っていないことを確認する。
  確認できなければ報告し、環境の複製や共有を行わない。
- Power BI 接続用の MCP サーバーを使用しない。
- Microsoft の公式APIを優先する。
- Power BI Desktop に依存しない。
- Power BI のブラウザー操作に依存しない。

# 15. 最終報告

以下を表形式で報告する。

- インストールしたツールとバージョン
- 開発環境のディレクトリ構成
- ネットワーク接続結果
- 認証結果
- 各APIの接続結果
- 利用可能なリソース
- 作成・取得・更新・削除の検証結果
- ライセンスや容量による制限
- 共通モジュールの利用方法
- 保存したクラウド環境設定
- 未解決の問題
- 今後のタスクで必要な操作

# 実行方針

計画や手順の提示だけで終了しないこと。

実際に環境を構築し、API を実行し、
動作検証と再利用可能な設定ドラフトの
保存まで実施すること。

エラーが発生した場合は原因を調査し、
解決可能な問題は自律的に修正すること。

認証操作など、私の操作が不可欠な場合のみ
操作を依頼すること。
```

#PowerBI #MicrosoftFabric #Codex #RESTAPI #DAX
