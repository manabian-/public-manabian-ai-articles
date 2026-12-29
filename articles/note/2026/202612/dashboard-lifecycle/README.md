# Databricks の公開版 API が新しい名前を返したら、再公開済みと言えるか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。実機操作と出力の照合も生成AIが行いました。

## この記事の全体像

売上ダッシュボードの名前を変えると、再公開する前に公開版 API も新しい名前を返しました。公開版の作成時刻が動いたのは再公開したときです。公開履歴を追うなら、名前と作成時刻を別々に記録します。

![Databricks AI/BI ダッシュボード 実機検証シリーズ 第1回。公開版の名前と時刻。売上カウンターを公開。名前を v1 から v2 に変更。公開版 GET は v2、時刻は同じ。再公開後に作成時刻が変化。名前と公開時刻を別々に記録](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/01327634abc8ddbc0ce9a654f07efe6603fede37/articles/note/2026/202612/dashboard-lifecycle/images/01-overview.png)

図は API の実測を整理したものです。再公開前にも公開版の名前は変わり、作成時刻は変わりませんでした。

## 「名前が変わった」をどう読むか

リリース後の確認で、公開版の名前に v2 と出ています。これで v2 のグラフも公開されたと判断してよいでしょうか。名前だけでは判断できません。公開版の作成時刻が変わっても、意図したグラフと公開内容の一致までは分かりません。

公式の Published Dashboard API では、`revision_create_time` は現在の公開版が作られた時刻です。一方、下書きの `etag` は更新時の競合を検出するために渡せる値です。今回の観測では、表示名だけを変えても、この2項目はどちらも変わりませんでした。

## 売上カウンターを用意する

2026年12月30日（日本時間）に AWS 版 Databricks と Serverless SQL Warehouse を使いました。作成と公開ができる専用フォルダーを選び、親と新規ダッシュボードのアクセス権を確認しています。Warehouse の利用権限も必要です。

入力は次のリンクの `sales.lvdash.json` です。架空の8明細から売上を合計するカウンターを1ページに置きました。SQL で確かめた合計は1,800円です。カウンターの画面表示は全工程で未確認です。以下は金額だけで検算する短縮例です。

```sql
SELECT SUM(sales)
FROM VALUES (400), (200), (200), (200),
            (200), (150), (250), (200) AS t(sales)
```

[検証用の売上ダッシュボード定義（sales.lvdash.json）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2026/202612/dashboard-lifecycle/sales.lvdash.json)

API の起点は `/api/2.0/lakeview/dashboards` です。POST で固有の表示名、親パス、Warehouse ID と空のページを指定します。戻り値の `dashboard_id` を起点の末尾に付けたパスを D とします。

GET D で得た `etag` と、ファイル全体を文字列にした `serialized_dashboard` を PATCH D に渡します。再取得した定義を JSON として照合し、アクセス範囲が意図どおりなら次の操作で公開します。ここでいう限定公開は、公開前の ACL 応答に管理グループの管理権限だけが現れた検証用の場所で、共有先を追加せずに公開したという意味です。末尾の Dashboard API の公開設定にある embed_credentials はデータへのアクセス方法に関する設定です。公開後の実際の閲覧範囲は検証していません。山括弧は自分の値に置き換えます。

```http
POST D/published
{
  "warehouse_id": "<使用するWarehouseのID>",
  "embed_credentials": false
}
```

## 変更箇所を一つに絞る

最初は、再公開まで公開版の名前も v1 のままだろうと予想しました。そこで、GET D/published で名前と作成時刻を記録し、下書きの名前だけを変えました。次はリクエストの要点です。実際の名前の共通部分は demo に置き換えています。

```http
PATCH D
{
  "etag": "<下書きの最新値>",
  "display_name": "demo_v2"
}
```

GET D で同じ ID、同じカウンター定義、新しい名前を確認しました。そのあと、再公開の前後で GET D/published を実行しました。以下は短時間の1試行を抜き出したものです。時刻欄は revision_create_time（UTC）です。

```text
初回公開     demo_v1   19:29:52.377
改名後       demo_v2   19:29:52.377
再公開後     demo_v2   19:29:53.482
```

改名後の行が予想と違います。逆に、再公開の前後だけを見れば、名前はまったく同じです。名前だけで公開を検知すると、改名を公開と取り違えたり、同名の再公開を見落としたりします。

## ページ名だけを変えるとどうなるか

今度は定義内の `pages[0].displayName` だけを Overview から Overview 2 に変え、最新の etag を添えて定義全体を PATCH しました。

下書きを再取得すると変更後の JSON と一致し、etag も変わりました。この時点で公開版の作成時刻は 19:29:53.482 のままです。定義を元に戻すと、下書きの etag は変更直後の値から再び変わりました。改名では変わらなかったので、改名の検知には使いません。

最小ページの作成直後には、送信時になかった `pageType` も返りました。最小の入力をそのまま比較基準にすると、この差まで変更と数えてしまいます。保存後に一度読み直してから、比較したい項目を決めるのが実用的です。

## リリース記録に残すもの

運用するなら、対象 ID と表示名、公開操作の前後の作成時刻を残し、下書きの表示名、定義、etag も直前直後で照合します。これは記録方法の提案です。公開内容そのものは閲覧画面で別途確認する必要があります。時刻だけから変更箇所を復元することはできません。今回も公開版 API で取得したのはメタデータです。閲覧画面での表題、ページ名、売上の表示やデータ再計算の有無は未確認です。

最後に DELETE D/published の後で公開版の GET は 404、下書きは ACTIVE でした。さらに DELETE D の後で下書きは TRASHED になりました。公開解除後も編集対象が残るので、一時検証ではここまで確認します。

## 参考資料

[ダッシュボード CRUD API](https://docs.databricks.com/aws/ja/dashboards/tutorials/dashboard-crud-api)

[公開と共有](https://docs.databricks.com/aws/ja/dashboards/share/share)

[Dashboard API](https://docs.databricks.com/api/lakeview/v1/dashboard)

[Published Dashboard API](https://docs.databricks.com/api/lakeview/v1/published-dashboard)
