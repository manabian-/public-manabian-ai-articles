# Databricks の更新スケジュールを停止中で登録し、購読0件と削除を確かめる

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。実機操作と出力の照合も生成AIが行いました。

## この記事の全体像

売上ダッシュボードに毎日 08:00 UTC のスケジュールを停止状態で登録できました。個別取得で設定を、一覧で登録の有無を確認し、購読は0件、削除後は個別取得が 404 でした。定期実行やデータ更新の成否は、この確認だけでは分かりません。

![Databricks AI/BI ダッシュボード 実機検証シリーズ 番外編。停止中の更新設定。公開後の設定は 0 件。毎日 08:00 UTC を停止状態で登録。一覧に登録あり、購読は 0 件。削除後に個別 GET は 404。設定確認と更新実行を分ける](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/01327634abc8ddbc0ce9a654f07efe6603fede37/articles/note/2026/202612/dashboard-schedule/images/01-overview.png)

図は API の実測を整理したものです。時刻、停止状態、購読一覧をそれぞれ確認してから設定を削除しました。

## 朝8時に何が起きる設定か

公式ガイドでは、更新のみの利用と、通知を受ける購読を分けています。運用に入る前に確かめたかったのは、予定の時刻が正しく登録されていて、試験用の設定に購読先が付いていないことです。

Schedule API は定期的にクエリを実行してキャッシュを更新し、購読者にスナップショットを送る仕組みを説明しています。購読0件で稼働した場合の更新は未検証です。確認したのは PAUSED という設定値で、予定時刻に実行が抑止されるかは未検証です。今回は設定ミスを見つける段階を想定し、初めから PAUSED を指定しました。停止中の設定で購読が0件だったという観測から、稼働中のキャッシュ更新や通知の挙動は推測できません。

## 売上カウンターを用意する

2026年12月30日（日本時間）に AWS 版 Databricks と Serverless SQL Warehouse を使いました。作成と公開ができる専用フォルダーを選び、親と新規ダッシュボードのアクセス権を確認しています。Warehouse の利用権限も必要です。

入力は次のリンクの `sales.lvdash.json` です。架空の8明細から売上を合計するカウンターを1ページに置きました。SQL で確かめた合計は1,800円です。カウンターの画面表示は全工程で未確認です。以下は金額だけで検算する短縮例です。

```sql
SELECT SUM(sales)
FROM VALUES (400), (200), (200), (200),
            (200), (150), (250), (200) AS t(sales)
```

[検証用の売上ダッシュボード定義（sales.lvdash.json）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2026/202612/dashboard-schedule/sales.lvdash.json)

API の起点は `/api/2.0/lakeview/dashboards` です。POST で固有の表示名、親パス、Warehouse ID と空のページを指定します。戻り値の `dashboard_id` を起点の末尾に付けたパスを D とします。

GET D で得た `etag` と、ファイル全体を文字列にした `serialized_dashboard` を PATCH D に渡します。再取得した定義を JSON として照合し、アクセス範囲が意図どおりなら次の操作で公開します。ここでいう限定公開は、公開前の ACL 応答に管理グループの管理権限だけが現れた検証用の場所で、共有先を追加せずに公開したという意味です。末尾の Dashboard API の公開設定にある embed_credentials はデータへのアクセス方法に関する設定です。公開後の実際の閲覧範囲は検証していません。山括弧は自分の値に置き換えます。

```http
POST D/published
{
  "warehouse_id": "<使用するWarehouseのID>",
  "embed_credentials": false
}
```

## 時刻と停止状態を別々に読む

実測では別試験の改名、再公開、ページ名の編集と復元を挟んでいます。以下の最短手順だけでの通し試験はしていません。

スケジュールを管理できる主体で、GET D/schedules で一覧が空、次ページもないことを確認しました。既存のスケジュールに触れないためです。次のリクエストで1件だけ作成しました。

```http
POST D/schedules
{
  "display_name": "demo_refresh",
  "pause_status": "PAUSED",
  "cron_schedule": {
    "quartz_cron_expression": "0 0 8 * * ?",
    "timezone_id": "UTC"
  }
}
```

先頭から秒、分、時なので、時は8です。日本時間で運用するチームにとっては毎日17時に相当します。画面のローカル時刻を想定して「朝8時」とだけ記録すると、引き継ぎで9時間ずれる可能性があります。

作成応答の schedule_id を S として、個別の GET と一覧の GET をそれぞれ実行しました。個別応答の ID は S と一致し、一覧にも S が含まれました。次は個別応答の抜粋です。

```text
pause_status              PAUSED
quartz_cron_expression    0 0 8 * * ?
timezone_id               UTC
```

## 購読一覧の空応答をどう数えたか

GET D/schedules/S/subscriptions の応答は空のオブジェクトでした。空配列が明示されたわけではありません。今回は次のように、購読の項目がなければ空のリストとして数え、続きのページの有無も確認しました。

```python
count = len(s.get("subscriptions", []))
more = bool(s.get("next_page_token"))
```

この短い集計式は想定外のキーだけを含む応答も0件と数えます。運用では HTTP 成功を確認し、次の検査を集計の前に追加します。これは改善例で、実機試験には含めていません。

```python
if not isinstance(s, dict) or (s and not isinstance(s.get("subscriptions"), list)):
    raise ValueError("Unexpected response")
```

スケジュール一覧でも同じように形式を確認します。次ページがあれば最後まで取得し、形式が違えば判定を保留します。

結果は 0 件、次ページなしでした。ここで確認したのは、この設定について API が返した範囲です。購読の追加、メール送信、停止解除は行っていません。

## 削除後も二通りで確認する

DELETE D/schedules/S の後、同じ設定を取得すると HTTP 404 の NOT_FOUND が返り、一覧の先頭ページも0件でした。その後で限定公開を解除し、テスト用の下書きをごみ箱に移しました。

私なら、設定の受け入れ条件に「時刻とタイムゾーン」「停止状態」「対象 ID」「購読一覧」を入れます。運用開始の判断には、さらに予定時刻の実行履歴と更新前後の値が必要です。上記の定義の VALUES は固定なので、再計算しても値は変わりません。鮮度を試すには、変更可能な専用テーブルに切り替え、変更前の値を記録して1行追加します。購読がないことと実行の許可を確認した上で停止を解除し、手動更新を避け、予定時刻の実行履歴と表示値を照合して再停止します。今回の売上1,800円は元の SQL の検算値です。更新後の画面を確認した値ではありません。

## 参考資料

[スケジュールと購読](https://docs.databricks.com/aws/ja/dashboards/share/schedule-subscribe)

[Dashboard API](https://docs.databricks.com/api/lakeview/v1/dashboard)

[Schedule API](https://docs.databricks.com/api/lakeview/v1/schedule)

[Subscription API](https://docs.databricks.com/api/lakeview/v1/subscription)
