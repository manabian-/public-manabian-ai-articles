# Databricks のダッシュボードを複製して上書きする。ID はいつ変わったか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。実機操作と出力の照合も生成AIが行いました。

## この記事の全体像

Workspace API で複製した売上ダッシュボードは、定義が原本と一致していても公開版の取得は 404 でした。複製先の resource_id は最初の Lakeview GET を挟んで変わり、上書きの直前と直後では同じでした。移送時には取得のタイミングも記録します。

![Databricks AI/BI ダッシュボード 実機検証シリーズ 第2回。複製と上書きの違い。公開済みの売上定義を複製。複製の公開版 GET は 404。複製を公開し、ページ名を上書き。直前と直後で dashboard_id は同じ。定義と公開状態を分けて照合](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/01327634abc8ddbc0ce9a654f07efe6603fede37/articles/note/2026/202612/dashboard-transfer/images/01-overview.png)

図は API の実測を整理したものです。新規取込と上書きの間に、複製先のLakeview の応答 ID と Workspace の再取得値を照合します。

## 原本とコピー、何を比べるか

公式の Workspace API チュートリアルは、インポート後の `resource_id` を Lakeview API で使える識別子として紹介しています。では、最初に控えた値と上書き後の値が違ったら、上書きで別物になったと言えるでしょうか。今回は、その間にもう一つ観測点を置きました。

## 売上カウンターを用意する

2026年12月30日（日本時間）に AWS 版 Databricks と Serverless SQL Warehouse を使いました。作成と公開ができる専用フォルダーを選び、親と新規ダッシュボードのアクセス権を確認しています。Warehouse の利用権限も必要です。

入力は次のリンクの `sales.lvdash.json` です。架空の8明細から売上を合計するカウンターを1ページに置きました。SQL で確かめた合計は1,800円です。カウンターの画面表示は全工程で未確認です。以下は金額だけで検算する短縮例です。

```sql
SELECT SUM(sales)
FROM VALUES (400), (200), (200), (200),
            (200), (150), (250), (200) AS t(sales)
```

[検証用の売上ダッシュボード定義（sales.lvdash.json）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2026/202612/dashboard-transfer/sales.lvdash.json)

API の起点は `/api/2.0/lakeview/dashboards` です。POST で固有の表示名、親パス、Warehouse ID と空のページを指定します。戻り値の `dashboard_id` を起点の末尾に付けたパスを D とします。

GET D で得た `etag` と、ファイル全体を文字列にした `serialized_dashboard` を PATCH D に渡します。再取得した定義を JSON として照合し、アクセス範囲が意図どおりなら次の操作で公開します。ここでいう限定公開は、公開前の ACL 応答に管理グループの管理権限だけが現れた検証用の場所で、共有先を追加せずに公開したという意味です。末尾の Dashboard API の公開設定にある embed_credentials はデータへのアクセス方法に関する設定です。公開後の実際の閲覧範囲は検証していません。山括弧は自分の値に置き換えます。

```http
POST D/published
{
  "warehouse_id": "<使用するWarehouseのID>",
  "embed_credentials": false
}
```

## 公開した原本を別パスへ複製する

GET D の `path` を使い、GET /api/2.0/workspace/export に format=AUTO を指定します。返った content を Base64 デコードして JSON を読みます。今回の最上位キーは datasets と pages でした。

同じフォルダー内で、固有のファイル名を付けたパスが get-status で 404 になることを確認します。次の content には定義 JSON を UTF-8 にして Base64 化した文字列を入れます。

```http
POST /api/2.0/workspace/import
{
  "path": "<専用の新規パス>.lvdash.json",
  "format": "AUTO",
  "overwrite": false,
  "content": "<定義のBase64>"
}
```

以下は途中の取得を追加した1試行の結果です。取込と上書きの後はそれぞれ3秒待ってから調べました。最小ページ作成直後は pageType が補われましたが、ここで比較するのは売上定義を保存した後の JSON 同士です。複製先を再エクスポートすると、JSON は原本と一致しました。データセット、ページ、カウンターは各1つで、フィルターは設けていません。複製先の下書きで Warehouse ID の値を確認できず、公開版の GET は 404 でした。原本の公開を確認していても、複製の公開状態は別に調べる必要があります。

## 途中で ID を取り直した理由

初回は、取込直後の resource_id を使うと下書きは読めたのに、複製の公開処理中に 404 を観測しました。初回コードでは公開 POST が正常に戻った後にだけ解除処理を登録し、続けて公開版を GET します。解除処理が動いた記録と合わせると、404 はこの GET で起きたと判断できます。原因と ID 変化との関係は未確認です。そこで別の専用コピーで次の順に調べました。

同じパスを GET /api/2.0/workspace/get-status で2回読み、返った resource_id を R1 と呼びます。R1 で Lakeview の下書きを取得すると、応答の dashboard_id は別の値 R2 でした。すぐに同じパスを読み直しました。R1 と R2 は説明用の記号です。

```text
操作                     resource_id
取込後の確認 1回目        R1
取込後の確認 2回目        R1
Lakeview GET の後         R2
上書き直前                R2
上書き直後の確認          R2
```

パスは文字列のままでは一致せず、先頭のワークスペースを示す接頭辞（/Workspace）を双方から除くと一致しました。この間、比較した Workspace の object_id は同じでした。R2 は原本の dashboard_id とも異なります。変化を観測した区間は絞れましたが、GET 自体が値を変えたのか、時間経過によるのかは分かりません。

## 同じパスにページ名だけを上書きする

まず同じパスに overwrite=false でもう一度送ると、HTTP 400、`RESOURCE_ALREADY_EXISTS` でした。この時点で Lakeview GET の dashboard_id と再取得した resource_id の一致を確認してから使うことを勧めます。一致しない場合は中断します。次に R2 を使って複製先の ACL を確認し、Warehouse を明示して複製を限定公開しました。

複製の定義で `pages[0].displayName` を Overview から Overview 2 に変更しました。手元の定義と取得内容、直前の etag、パスの識別子を確認し、同じインポートで overwrite=true を指定しました。同じ環境の改名試験では etag が変わりませんでした。名前も別途比較するのが安全です。この事前確認と書き込みの間の競合は防げないので、共同編集のない専用コピーだけを使います。

再出力は変更後の JSON と一致し、原本の再出力も変更前のままでした。複製の etag は変化し、dashboard_id、取得した ACL の役割と権限の組み合わせ、公開版の作成時刻は同じでした。上書きしたのは下書きです。公開版のページ内容と原本からの ACL 継承は未確認です。公開時刻はどちらも 19:30:35.343 UTC です。

## 移送手順にどこまで含めるか

私なら定義の比較に加え、複製先のパスと名前、Lakeview が返す ID、Warehouse、公開版の有無と作成時刻を確認します。別の改名試験では同じ作成時刻のまま公開版 API の名前が変わりました。時刻だけで全項目の一致は判断できません。公開内容も移送の対象なら、再公開の要否を確認し、閲覧画面で意図したページ名や値と照合してから完了とします。とくに R1 と最後の R2 だけを残した場合、上書きの影響を誤読してしまいます。

今回確認したのは同じフォルダー内の API 操作です。他の環境への移送、画面の置換メニュー、フィルターの継承、ユーザー別の閲覧結果は未確認です。初回は上書き後に取得した ID で TRASHED を確認し、その後に取込直後の ID で削除を試すと 404 になりました。取込直後の ID の 404 だけでは片付いたと判断できません。

途中の取得を追加した試行では複製で公開解除、公開版の 404 と下書きの ACTIVE の確認、ごみ箱移動、TRASHED の確認までを行い、次に原本でも同じ順で片付けました。

## 参考資料

[Workspace API による操作](https://docs.databricks.com/aws/ja/dashboards/tutorials/workspace-dashboard-api)

[エクスポート、インポート、置換](https://docs.databricks.com/aws/ja/dashboards/automate/import-export)

[Dashboard API](https://docs.databricks.com/api/lakeview/v1/dashboard)

[Published Dashboard API](https://docs.databricks.com/api/lakeview/v1/published-dashboard)
