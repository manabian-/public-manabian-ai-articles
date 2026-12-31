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

## 画面で見えた100行と、売上額の「36M」

共有された3枚の画面では、モデルビューに Sales テーブルとメジャーがあり、DAX クエリビューには6列100行の結果が表示されています。ここで実行されたのは `TOPN(100, 'Sales')` です。全件を数えた先ほどの `COUNTROWS` とは、見ている件数が違います。

レポート画面には、月別の売上と目標を比べる折れ線グラフと、商品別・地域別の横棒グラフが表示されました。年間では目標を上回っていますが、8月の売上は目標線を下回っています。

![売上額36,387,500円、目標34,344,000円、達成率約105.9501%、粗利額12,366,388円と画面の表示を比較](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d49b96009d141f4346b303714d578f42141ddf03/articles/note/2027/202701/codex-powerbi/images/02-values.png)
カードの M は百万単位です。表示上の36Mと34Mから計算すると、達成率にずれが出ます。

36を34で割ると約105.9%です。一方、メジャー `DIVIDE([売上額],[売上目標])` は丸める前の金額で計算するため、小数第1位まで表示すると画面どおりの106.0%になります。

## 自動化できた範囲

今回、Codex Cloud は MCP サーバーや Power BI の画面操作を使わずに、モデルの作成、データ更新、レポートの作成、接続先の照合まで実行しました。利用者はデバイスコード認証と、完成した画面の確認を担当しました。

同じ処理を自動化するなら、作成要求が 202 を返した時点で成功とすると、今回の初回の失敗を見落とします。処理状態が `Succeeded` になったことと、レポートが意図したモデルを参照していることを別々に確認するのがポイントです。無人での認証や外部データソースの定期更新は試していません。

## 参考資料

[Fabric REST API でセマンティックモデルを作成する](https://learn.microsoft.com/en-us/rest/api/fabric/semanticmodel/items/create-semantic-model)

[Fabric REST API でレポートを作成する](https://learn.microsoft.com/en-us/rest/api/fabric/report/items/create-report)

[Power BI REST API で DAX クエリを実行する](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/execute-queries-in-group)

[Fabric REST API の非同期処理を追跡する](https://learn.microsoft.com/en-us/rest/api/fabric/articles/long-running-operation)

## 接続確認に使ったプロンプト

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

#PowerBI #MicrosoftFabric #Codex #RESTAPI #DAX
