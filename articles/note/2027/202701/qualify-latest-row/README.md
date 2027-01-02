# Databricks SQL の QUALIFY で最新1行を選ぶとき、更新時刻が同じならどの行が残るか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks SQL の QUALIFY 句でウィンドウ関数の結果を絞り込む処理の検証記事です。

[QUALIFY 句](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-qualify)

[ROW_NUMBER 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/row_number)

[RANK 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/rank)

[MAX 関数](https://docs.databricks.com/aws/en/sql/language-manual/functions/max)

## この記事の全体像

最新時刻が同じ2行に異なるステータスが入っていると、更新時刻だけで順位を付けても、顧客ごとにどの1行が残るかは決まりません。同時刻のときだけ大きいイベントIDを優先すると、記載順・逆順・遅着追加の3条件とも顧客AはID 3の active になりました。

![最新時刻が同じ2行に異なるステータスが入っていると、更新時刻だけで順位を付けても、顧客ごとにどの1行が残るかは決まりません。同時刻のときだけ大きいイベントIDを優先すると、記載順・逆順・遅着追加の3条件とも顧客AはID 3の active になりました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/qualify-latest-row/images/01-overview.png)

## 1行ずつ返っていても、顧客Aの状態が変わる

顧客Aの11時の履歴には、ID 2の `inactive` とID 3の `active` が並びます。顧客Bの最新は12時の1件だけです。ここでは**時刻が同じ場合に限って、大きいイベントIDを優先する**という業務ルールを置きます。

公式仕様では、`ROW_NUMBER()` は同順位にも別の番号を振り、並び順が一意でなければ結果は非決定的です。`QUALIFY` はその番号などで行を絞ります。順位を決めるのは `OVER` 内の `ORDER BY` です。

## 同じ履歴に4通りのSQLを適用する

2027年1月2日（日本時間）、Codex が AWS Databricks の Serverless SQL Warehouse（2026.49、UTC）で実行しました。対象は Databricks SQL です。公式資料では QUALIFY は Databricks Runtime 10.4 LTS 以上にも対応しています。既存の Warehouse で[クエリを実行できる権限（CAN USE など）](https://docs.databricks.com/aws/en/security/auth/access-control/)を使います。テーブル作成は不要です。

対照の `max_join` は顧客別の最大時刻に一致した行をすべて返すので、Aが2行、Bが1行と予想しました。同率を残す `rank_time` も同じ予想です。時刻だけの `rn_time` ならAはID 2か3のどちらか、時刻とIDを使う `rn_id` ならID 3と予想しました。

```sql
WITH events(customer_id, updated_at, event_id, status) AS (
    VALUES
        ('A', TIMESTAMP '2026-12-01 10:00:00', 1, 'active'),
        ('A', TIMESTAMP '2026-12-01 11:00:00', 2, 'inactive'),
        ('A', TIMESTAMP '2026-12-01 11:00:00', 3, 'active'),
        ('B', TIMESTAMP '2026-12-01 09:00:00', 4, 'active'),
        ('B', TIMESTAMP '2026-12-01 12:00:00', 5, 'inactive')
),
latest AS (
    SELECT customer_id, MAX(updated_at) AS updated_at
    FROM events
    GROUP BY customer_id
)
SELECT 'max_join' AS method, e.*
FROM events e JOIN latest l
    ON e.customer_id = l.customer_id AND e.updated_at = l.updated_at
UNION ALL
SELECT 'rn_time', * FROM events
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id ORDER BY updated_at DESC
) = 1
UNION ALL
SELECT 'rn_id', * FROM events
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id ORDER BY updated_at DESC, event_id DESC
) = 1
UNION ALL
SELECT 'rank_time', * FROM events
QUALIFY RANK() OVER (
    PARTITION BY customer_id ORDER BY updated_at DESC
) = 1
ORDER BY method, customer_id, event_id;
```

結果をイベントIDで示します。どの方法でもBはID 5（inactive）でした。表の中央3列はAに残ったID、右端は各条件でのAとBの合計行数です。

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/qualify-latest-row/images/02-table.png)

逆順では VALUES の5行をID 5から1の順に並べ直しました。行末のカンマは最後の行（ID 1）だけ外します。遅着のケースでは元の5行に戻し、末尾にカンマを付けて次の行を追加しました。

```sql
('A', TIMESTAMP '2026-12-01 10:30:00', 6, 'inactive')
```

3条件で各1回、予想の範囲内でした。`rn_time` では記載順で inactive、逆順で active になりました。記載順を逆にすれば必ず結果が変わるという保証はありません。末尾の ORDER BY は表示順をそろえるだけです。

## ID 6が選ばれなかった理由

追加したID 6は10時30分の履歴です。`rn_id` はまず時刻を比較するため、11時の2行が先に来ます。そこで初めてIDの大小が効きます。遅着は古い履歴を入力に加えて模擬しました。ストリーミングの処理は検証していません。

同時刻の履歴をすべて残すなら、上の `rank_time` のように、更新時刻だけで順位を付けて1位をすべて残します。1行に絞るなら、業務上の優先順を確認し、顧客内で順序が一意になるまでキーを指定します。ランダムなIDの大小に業務上の意味があるとは限りません。今回の入力にはNULLも、同一顧客で時刻とIDがともに一致する行もありません。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/qualify-latest-row/README.md)

#Databricks #SQL #ウィンドウ関数 #データ分析 #データエンジニアリング
