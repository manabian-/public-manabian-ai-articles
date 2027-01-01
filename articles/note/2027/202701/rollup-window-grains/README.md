# リアルタイム分析の集計テーブルをどう設計するか？1分・5分・1時間粒度の使い分けを検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、ダッシュボードで集計期間を動かしたときに、どの粒度のテーブルなら明細と同じ答えを返せるかを Databricks SQL で調べます。

[Databricks Blog の取引会社の事例](https://www.databricks.com/blog/how-global-trading-firm-runs-real-time-dashboards-100x-more-data)

[時間帯を区切る window の仕様](https://docs.databricks.com/aws/en/sql/language-manual/functions/window)

## この記事の全体像

09:03 から 09:08 までの5分間を見たいとき、5分集計を使えるでしょうか。09:00 起点の5分集計では、欲しい時間帯が2つの集計区間にまたがります。今回、**明細と1分集計では合計70** になりましたが、重なる5分区間を両方足すと150になりました。

![09:03 以上 09:08 未満の合計。明細と1分集計は70、重なる5分区間の合算は150](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/35d32d10a46b1c099a0ddf593a49e62ccfc7f8eb/articles/note/2027/202701/rollup-window-grains/images/01-overview.png)

2026年12月29日公開の公式ブログでは、取引会社が1分、5分、1時間の集計結果を Delta テーブルに保存しています。この粒度を参考に、期間の境界、平均と顧客数、遅着した明細の扱いを調べました。

## 6行を3種類の時間帯にまとめる

2027年1月1日（日本時間）、AI エージェントが AWS の Serverless SQL Warehouse（Databricks SQL 2026.49、タイムゾーンは Etc/UTC）で実行しました。例の時刻は UTC です。作成・更新・参照には UTC のセッションを使います。先頭の確認クエリを単独で実行し、`current_timezone()` が `UTC` または `Etc/UTC` の場合のみ先に進んでください。通常のバッチ SQL で設計を確認しています。Lakehouse//RT、ストリーミングの遅延や事例の性能は検証対象外です。

各イベントは1回だけ登録される前提です。顧客 ID を重複排除しても、再送による同じ明細の二重計上は防げません。

実機では Unity Catalog に専用カタログとスキーマを作りました。以下は空の検証用スキーマを選択し、テーブル名の修飾を省いた例です。ウェアハウスの CAN USE、対象の USE CATALOG、USE SCHEMA、CREATE TABLE と、テーブルを読み書きできる権限が必要です。新設する場合は CREATE CATALOG と CREATE SCHEMA も必要です。

```sql
SELECT current_version().dbsql_version, current_timezone();

CREATE TABLE events (
    event_time TIMESTAMP NOT NULL,
    customer_id STRING NOT NULL,
    amount INT NOT NULL
) USING DELTA;

INSERT INTO events VALUES
    (TIMESTAMP '2027-01-01 09:00:00', 'A', 10),
    (TIMESTAMP '2027-01-01 09:00:30', 'B', 20),
    (TIMESTAMP '2027-01-01 09:04:59', 'A', 30),
    (TIMESTAMP '2027-01-01 09:05:00', 'A', 40),
    (TIMESTAMP '2027-01-01 09:09:59', 'C', 50),
    (TIMESTAMP '2027-01-01 09:10:00', 'B', 60);

SELECT COUNT(*), SUM(amount), AVG(amount), COUNT(DISTINCT customer_id)
FROM events;
```

手計算どおり、6件、合計210、平均35、顧客3人でした。次の SQL で5分集計を作り、テーブル名と2か所の時間幅をそれぞれ `m1` と `'1 minute'`、`h1` と `'1 hour'` に替えて残りも作ります。

```sql
CREATE TABLE m5 USING DELTA AS
SELECT
    window(event_time, '5 minutes') AS w,
    SUM(amount) AS total,
    COUNT(*) AS n,
    AVG(amount) AS mean_amt,
    COUNT(DISTINCT customer_id) AS customers,
    sort_array(collect_set(customer_id)) AS ids
FROM events
GROUP BY window(event_time, '5 minutes');

SELECT w.start, w.end, total, n, mean_amt, customers, ids
FROM m5 ORDER BY w.start;
```

`window` は移動幅を省くと重ならない区間を作ります。[PySpark の window リファレンス](https://docs.databricks.com/aws/en/pyspark/reference/functions/window)では開始を含み、終了を含みません。実測でも 09:04:59 の30は最初の区間、09:05:00 の40は次の区間に入りました。

![5分ごとの売上と顧客数](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/62a99686cea01f3604ed8680173e4ddd9fecd8c3/articles/note/2027/202701/rollup-window-grains/images/02-table.png)

## 行数を減らしても平均と顧客数を保てるか

次のクエリを `m1`、`m5`、`h1` に対して実行します。

```sql
SELECT
    COUNT(*) AS bucket_rows, SUM(n) AS events, SUM(total) AS amount,
    AVG(mean_amt) AS simple_avg, SUM(total) / SUM(n) AS weighted_avg,
    SUM(customers) AS customer_sum,
    size(array_distinct(flatten(collect_list(ids)))) AS distinct_customers
FROM m5;
```

![集計粒度別の平均と顧客数](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/62a99686cea01f3604ed8680173e4ddd9fecd8c3/articles/note/2027/202701/rollup-window-grains/images/03-table.png)

いずれも6件、合計210を復元でき、集計行数は手計算の5、3、1と一致しました。明細がない区間は生成されません。各テーブルの金額合計に対する `EXPLAIN` では、いずれも `PhotonScan` と `PhotonAgg` を確認しました。表は再集計対象の論理行数です。物理的に読んだバイト数や実行時間は比較していません。

5分集計で平均を単純に平均すると、3件の区間も1件の区間も同じ重みになり、(20 + 45 + 60) ÷ 3 で約41.67になります。明細単位の平均は 210 ÷ 6 で35です。金額は今回すべて必須です。NULL を許す設計で `AVG(amount)` を再現するなら、分母には `COUNT(amount)` を保存し、0件の場合も考慮します。

顧客 A と B はそれぞれ2つの5分区間に登場し、人数の足し算では延べ5人になります。今回は検算用に [collect_set](https://docs.databricks.com/aws/en/sql/language-manual/functions/collect_set) で顧客 ID も残し、配列を結合して再び重複を取り除きました。人数だけを保存すると、区間をまたぐ同一顧客を識別できません。顧客が多い場合は配列のサイズも大きくなります。正確な人数が必要なら、明細や顧客別の集計も選択肢です。

## 09:03 以上 09:08 未満を指定する

```sql
SELECT COUNT(*), SUM(amount), AVG(amount), COUNT(DISTINCT customer_id)
FROM events
WHERE event_time >= TIMESTAMP '2027-01-01 09:03:00'
    AND event_time < TIMESTAMP '2027-01-01 09:08:00';
```

先ほどの再集計クエリにも、次の条件を1つずつ付けて比べました。表中の L と U はそれぞれ上の開始時刻と終了時刻の TIMESTAMP リテラルに置き換えます。

![09:03 以上 09:08 未満の集計条件](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/62a99686cea01f3604ed8680173e4ddd9fecd8c3/articles/note/2027/202701/rollup-window-grains/images/04-table.png)

完全に含まれる5分区間が0行のとき、実測では `SUM(n)` も NULL でした。これは期間内の明細が0件という意味ではありません。集計区間が指定期間を正しくカバーし、かつ明細が本当に0件なら、件数を `COUNT(*)` と同じ0にする設計例は `COALESCE(SUM(n), 0)` です。別の対照試験で、09:00 の1件だけを持つ CTE から 09:05 以上 09:10 未満を選ぶと、明細の件数は0、`SUM(n)` は NULL、補正後は0でした。集計行がないだけでは更新漏れと区別できないので、明細や更新完了の記録を確認してください。一部の区間だけ更新が漏れると合計が NULL にならないこともあり、COALESCE では検知できません。更新漏れの検知は未検証です。

明細の正解は 09:04:59 と 09:05:00 の2件、合計70、平均35、顧客は A の1人です。1分集計では件数と合計、合計を件数で割った平均、顧客 ID の重複を除いた人数が明細と一致しました。各分の人数を足すと A を2回数え、2人になります。重なる5分区間を足すと、09:00 台の10と20、09:09:59 の50まで入り、80多くなります。開始時刻だけで選ぶと 09:04:59 の30が抜け、09:09:59 の50が入るので、70 − 30 ＋ 50 で90になります。5分ごとの集計値からは、各金額が区間内の何分に発生したか分かりません。

## 遅れて届いた1件を反映する

```sql
INSERT INTO events VALUES (TIMESTAMP '2027-01-01 09:02:00', 'D', 70);
```

直後に明細は7件、合計280になりましたが、5分集計は6件、合計210のままでした。対象区間の明細がすべて残っていることが前提です。一部が欠けていると、少ない金額で上書きするおそれがあります。そこで、遅れた明細を含む区間を明細全体から再計算し、[REPLACE WHERE](https://docs.databricks.com/aws/en/delta/selective-overwrite) でその区間だけを書き換えます。

```sql
INSERT INTO m5 REPLACE WHERE w.start = TIMESTAMP '2027-01-01 09:00:00'
SELECT
    window(event_time, '5 minutes') AS w,
    SUM(amount) AS total, COUNT(*) AS n, AVG(amount) AS mean_amt,
    COUNT(DISTINCT customer_id) AS customers,
    sort_array(collect_set(customer_id)) AS ids
FROM events
WHERE event_time >= TIMESTAMP '2027-01-01 09:00:00'
    AND event_time < TIMESTAMP '2027-01-01 09:05:00'
GROUP BY window(event_time, '5 minutes');
```

1分は 09:02 から 09:03、1時間は 09:00 から 10:00 を対象に同じ手順を実行しました。置換条件の開始時刻、抽出範囲、窓幅、テーブル名を合わせて変更します。

最初の5分は予想どおり60から130になりました。更新後の集計行数は1分が6行、5分が3行、1時間が1行です。いずれも再集計すると、明細と同じ7件、合計280、平均40、顧客4人になりました。公式仕様で `REPLACE WHERE` が原子的に置き換えるのは対象テーブル内の条件に合う行です。今回は各テーブルを順番に更新しており、更新中に複数の粒度を読む場合の一貫性は保証していません。再計算中の新たな遅着や更新ジョブ同士の競合も試していません。検証後、専用カタログを削除して残存件数が0であることを確認しました。

## 集計区間に両端をそろえるとどうなるか

別の空のスキーマで初期の6行からやり直し、09:02 の遅着データは入れず、次の2行を追加してから5分と1時間の集計テーブルを作りました。

```sql
INSERT INTO events VALUES
    (TIMESTAMP '2027-01-01 10:00:00', 'A', 70),
    (TIMESTAMP '2027-01-01 11:00:00', 'D', 80);
```

明細には `event_time >= L AND event_time < U`、集計には `w.start >= L AND w.end <= U` を指定しました。予想どおり、次の値はどちらから計算しても一致しました。

![期間の両端を集計区間にそろえた結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/62a99686cea01f3604ed8680173e4ddd9fecd8c3/articles/note/2027/202701/rollup-window-grains/images/05-table.png)

終了時刻ちょうどの11:00の80は含みません。2時間分の平均を単純に平均すると52.5、人数の和は4人です。期間の両端が合っていても、平均は合計と件数、人数は顧客 ID から求める必要があります。

## 期間の端に合わせて粒度を決める

今回の結果と時間窓の定義から、合計と件数には次の使い分けを提案します。

- 正時から正時までの長期間は、1時間集計を使います。
- 5分刻みで開始と終了を選べる画面では、5分集計を使います。
- 1分刻みで期間を動かす画面では、1分集計を使います。秒単位の指定には明細を残します。

正時から正時までなら1分集計からも計算できます。粗い粒度を選ぶ狙いは再集計の対象行数を減らすことです。読み取り量、実行時間、費用の削減効果は測定していません。

長期間のうち完全に含まれる時間帯だけを粗い粒度で読み、両端を細かい粒度で補う設計も考えられます。組み合わせ自体は今回の試験範囲外です。区間の重複や抜けを防ぎ、平均に必要な分子と分母、顧客を識別する情報、遅着時に再計算する範囲を併せて決めておくのがポイントです。

公式資料は2027年1月1日参照。上記の関数と選択的上書きの文書は2026年12月23日更新です。

#Databricks #DatabricksSQL #DeltaLake #データモデリング #リアルタイム分析
