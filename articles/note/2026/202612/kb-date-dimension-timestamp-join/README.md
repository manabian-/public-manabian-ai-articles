# Databricks で日付ディメンションとタイムスタンプを正しく結合する方法

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL で売上の発生時刻と日付ディメンションを結合し、時刻の扱いで売上がいくら変わるかを検証します。

[to_date](https://docs.databricks.com/aws/en/sql/language-manual/functions/to_date) ・ [型変換の規則](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-datatype-rules) ・ [TIMESTAMP_NTZ](https://docs.databricks.com/aws/en/sql/language-manual/data-types/timestamp-ntz-type)

## この記事の全体像

売上7件を LEFT JOIN したら、7件残ったのに日別売上が1,000少ない。なぜでしょうか。今回、日付と時刻を直接比較すると午前0時の2件しか一致せず、日付に変換すると本来の5件が一致しました。

![時刻付きの売上 7件  →  日付別に照合。日付と直接比較 → 午前0時の2件　合計 500。半開区間で比較 → 一致した5件　合計 1,500。両端を含む BETWEEN → 翌日0時の400が重なり、合計 1,900](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9d2a3d943423103d3c118b37b10c610ad991164b/articles/note/2026/202612/kb-date-dimension-timestamp-join/images/01-overview.png)

売上7件を日付と結合し、時刻の欠落、深夜の二重計上、業務日のずれを検証します。

|売上7件、合計2,800を日付3日分と照合|一致した行数|一致した売上|
|---|---:|---:|
|時刻と日付を直接比較|2|500|
|日付に変換、または翌日0時を含めずに比較|5|1,500|
|翌日0時まで両端を含める|6|1,900|
|12月1日を日付表に2回登録して日付で結合|8|2,100|

売上ファクトの入力件数だけを確認しても、日付キーの欠落には気づけません。逆に日付を二重に割り当てると、売上が増えて見えます。

## 日付が一致するとはどういうことか

[Databricks の Knowledge Base](https://kb.databricks.com/sql/left-join-resulting-in-null-values-when-joining-timestamp-column-and-date-column) は、TIMESTAMP と DATE の等号比較で右側の列が NULL になる例を挙げ、日付への変換を勧めています。ページの最終公開日は2026年8月26日です。これは仕様変更の日付を表すものではありません。

基本試験ではタイムゾーンの影響を分けるため、壁時計の時刻を表す TIMESTAMP_NTZ を使います。公式の型変換規則では DATE と TIMESTAMP_NTZ の共通型は TIMESTAMP_NTZ です。今回の直接比較では12月1日の日付が12月1日00時00分00秒に変わるので、10時30分の売上には一致しません。時刻の側を DATE に変換すれば同じ日の売上をまとめられます。

## 環境と前提

2026年12月31日（日本時間）、生成AIが AWS の既存 Serverless SQL Warehouse（Databricks SQL 2026.49）で実行しました。Warehouse を利用できる権限が必要です。記事の SQL は合成データだけで完結します。

さらに Serverless Jobs（DBR 19.19.x）では、raw から sales_date と整数キーを算出して専用の Delta テーブルに保存してから結合しました。検証用と公開用の Notebook で、行と金額の結果は Warehouse と一致しました。こちらの試験にはカタログ、スキーマ、テーブルの作成と削除に必要な権限を使いました。

公式資料では TIMESTAMP_NTZ は Databricks SQL と Databricks Runtime 13.3 LTS 以降が対象で、Public Preview です。この型を含む Delta テーブルの新規作成時には対応する機能が自動で有効になります。

既存の Delta テーブルに列を追加する場合は自動で有効になりません。公式資料のテーブル機能 `delta.feature.timestampNtz` を確認してください。有効化するとテーブルのプロトコルが上がります。今回、既存テーブルの変更は試していません。Photon のサポートは Databricks SQL または Runtime 15.4 以降です。他のクラウドや Edition の比較は行っていません。

## 売上時刻と日付キーを用意する

12月1日には午前0時、10時30分、日付が変わる1マイクロ秒前の売上があります。12月2日の午前0時には400を計上します。日付表にない12月4日と時刻不明の売上も残しました。

最初は日付へ変換してから結合します。d が日付表、raw が売上、f が日付と整数キーを追加した売上です。

```sql
WITH d(date_key, calendar_date) AS (
    VALUES (20261201, DATE '2026-12-01'),
           (20261202, DATE '2026-12-02'),
           (20261203, DATE '2026-12-03')
), raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
), f AS (
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw
)
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON CAST(f.sales_timestamp AS DATE) = d.calendar_date
ORDER BY f.id, d.date_key;
```

Delta 版を試すなら、新規テーブルだけを作れる専用スキーマで、上の CTE の raw 部分を使って次のように売上を保存します。既存の同名テーブルがある場合は実行を中止してください。

```sql
CREATE TABLE demo_sales_days USING DELTA AS
WITH raw(id, sales_timestamp, amount) AS (
    VALUES (1, TIMESTAMP_NTZ '2026-12-01 00:00:00', 100),
           (2, TIMESTAMP_NTZ '2026-12-01 10:30:00', 200),
           (3, TIMESTAMP_NTZ '2026-12-01 23:59:59.999999', 300),
           (4, TIMESTAMP_NTZ '2026-12-02 00:00:00', 400),
           (5, TIMESTAMP_NTZ '2026-12-02 12:00:00', 500),
           (6, TIMESTAMP_NTZ '2026-12-04 10:00:00', 600),
           (7, CAST(NULL AS TIMESTAMP_NTZ), 700)
)
SELECT *, CAST(sales_timestamp AS DATE) AS sales_date,
    year(sales_timestamp)*10000 + month(sales_timestamp)*100
        + day(sales_timestamp) AS date_key
FROM raw;
```

次に、d の定義は残し、raw と f の定義を `f AS (SELECT * FROM demo_sales_days)` に置き換えます。終わったら自分が作ったテーブルだけを `DROP TABLE demo_sales_days` で削除します。実機では名前を完全修飾し、専用カタログごと削除しました。

## 結合条件だけを変える

ここでの A〜F の時刻は TIMESTAMP_NTZ です。TIMESTAMP の場合はセッションのタイムゾーンで日付が変わるので、後述のように業務日を求めてから結合してください。

同じ入力で、ON の後から ORDER BY の前までを次の条件に置き換えます。A は午前0時の2件、B〜F は12月1日と2日の5件が一致すると予想しました。

|試験と結合条件|一致した売上 ID|一致した合計|
|---|---|---:|
|A `f.sales_timestamp = d.calendar_date`|1、4|500|
|B `CAST(f.sales_timestamp AS DATE) = d.calendar_date`|1〜5|1,500|
|C `TO_DATE(f.sales_timestamp) = d.calendar_date`|1〜5|1,500|
|D 当日以上、翌日未満|1〜5|1,500|
|E `f.sales_date = d.calendar_date`|1〜5|1,500|
|F `f.date_key = d.date_key`|1〜5|1,500|

全条件で左側の7行が残り、期待した ID、日付キー、金額と一致しました。B〜F の未一致は ID 6と7の2件、合計1,300です。ID 6は日付表の期間外、ID 7は時刻が NULL です。日付表を延長して救えるのは ID 6だけです。

書式指定のない TO_DATE は CAST AS DATE と同じ働きをします。D は次の半開区間です。先ほどの WITH 句を残し、最後の SELECT から置き換えます。

```sql
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp >= d.calendar_date
    AND f.sales_timestamp < d.calendar_date + INTERVAL 1 DAY
ORDER BY f.id, d.date_key;
```

## 12月3日を売上0で表示する

日付表を左側に置きます。同じ WITH 句に次の SELECT を続けます。

```sql
SELECT d.date_key, COUNT(f.id), COALESCE(SUM(f.amount), 0)
FROM d LEFT JOIN f ON f.sales_date = d.calendar_date
GROUP BY d.date_key ORDER BY d.date_key;
```

日付順に件数と金額は3件600、2件900、0件0でした。売上のない日も日付表の行はあるので、COUNT(*) では1件になってしまいます。ここでは NULL にならない売上 ID を数え、売上がない日の合計を COALESCE で0にしました。

## 売上が増える2つの失敗例

BETWEEN は上限も含みます。D の条件を次のように変えると、12月2日午前0時の ID 4が両日と一致し、1,500に400が加わりました。

```sql
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN d ON f.sales_timestamp BETWEEN d.calendar_date AND d.calendar_date + INTERVAL 1 DAY
ORDER BY f.id, d.date_key;
```

次は E の条件に戻し、日付表だけを変えます。

```sql
SELECT f.id, d.date_key, f.amount
FROM f LEFT JOIN (SELECT * FROM d UNION ALL SELECT * FROM d WHERE date_key=20261201) d ON f.sales_date = d.calendar_date
ORDER BY f.id, d.date_key;
```

ID 1、2、3がそれぞれ2行になりました。合計の増分は100＋200＋300で600です。この2例はどちらも SQL として成功します。売上 ID ごとに割り当てられた日付表の行数と、日付表で1日が1行かを確かめます。

## UTC の15時は東京では翌日

TIMESTAMP は絶対的な瞬間を表します。ここでは `SELECT current_timezone()` が `Etc/UTC` のセッションで実行しました。末尾の Z で UTC の瞬間を明示し、東京の壁時計の値を取り出すために1回だけ変換します。

```sql
WITH inst(ts) AS (
    VALUES (TIMESTAMP '2026-12-01 14:59:59Z'),
           (TIMESTAMP '2026-12-01 15:00:00Z')
), local_times AS (
    SELECT ts, from_utc_timestamp(ts, 'Asia/Tokyo') AS jst FROM inst
)
SELECT current_timezone(), CAST(ts AS STRING), CAST(to_date(ts) AS STRING),
    CAST(jst AS STRING), CAST(to_date(jst) AS STRING)
FROM local_times ORDER BY ts;
```

|UTC での表示|東京での表示|東京の業務日|
|---|---|---|
|12月1日 14:59:59|12月1日 23:59:59|12月1日|
|12月1日 15:00:00|12月2日 00:00:00|12月2日|

UTC での日付は両方12月1日でした。東京での日付は期待どおり1秒で切り替わりました。この SQL の jst は UTC セッションで日付を取り出すための中間値です。元のイベント時刻をこれで上書きしないでください。東京のセッションですでに現地時刻として表示される TIMESTAMP をさらに9時間進めると、別の日を割り当てる恐れがあります。

### 同じ瞬間を日付表に結合する

UTC セッションのまま、直前の2件を TIMESTAMP 型で日付表に結合しました。直接比較、UTC の日付、東京の業務日の3列を並べます。

```sql
WITH d(dt) AS (
    VALUES (DATE '2026-12-01'), (DATE '2026-12-02')
), e(id, ts) AS (
    VALUES (1, TIMESTAMP '2026-12-01 14:59:59Z'),
           (2, TIMESTAMP '2026-12-01 15:00:00Z')
)
SELECT e.id, a.dt AS direct_match, b.dt AS utc_day, j.dt AS tokyo_day
FROM e
LEFT JOIN d a ON e.ts = a.dt
LEFT JOIN d b ON to_date(e.ts) = b.dt
LEFT JOIN d j ON to_date(from_utc_timestamp(e.ts, 'Asia/Tokyo')) = j.dt
ORDER BY e.id;
```

直接比較は両方とも NULL、utc_day は両方12月1日、tokyo_day は順に12月1日、2日でした。タイムゾーンを明示して日付に変換した結果です。セッションを東京に切り替えた場合は未検証です。

## 実行計画と Gold 層での持ち方

Warehouse で WITH の前に `EXPLAIN FORMATTED` を付けました。A、B、E、F は `PhotonBroadcastHashJoin`、D は `PhotonBroadcastNestedLoopJoin` でした。A の右キーには `cast(calendar_date as timestamp_ntz)`、B の左キーには `cast(sales_timestamp as date)` が現れました。7件の計画だけから実データの性能や費用は比較できません。

Gold 層では発生した瞬間を TIMESTAMP で保持し、どのタイムゾーンで何時に日を区切るかを決めてから、業務日と日付キーを作ります。今回の整数キーは年月日から計算できる設計です。日付表が独自に採番する場合は、業務日で引いたキーを保存します。

BI やセマンティックレイヤーでは、このキーから日付表へ多対一で結合します。日付が未割り当ての売上も別に表示すれば、日別合計1,500と全体2,800の差を説明できます。

## まとめ

業務日のタイムゾーンと日付の切り替え時刻を決めたうえで、日単位の一致なら日付同士で結合し、境界時刻を指定するなら翌日の開始を除きます。日付表の重複、未一致の件数と金額、午前0時の売上が一度だけ計上されることを一緒に確認してください。

## 参考資料

- [Knowledge Base｜時刻と日付の LEFT JOIN](https://kb.databricks.com/sql/left-join-resulting-in-null-values-when-joining-timestamp-column-and-date-column)
- [to_date](https://docs.databricks.com/aws/en/sql/language-manual/functions/to_date)
- [型変換の規則](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-datatype-rules)
- [TIMESTAMP_NTZ](https://docs.databricks.com/aws/en/sql/language-manual/data-types/timestamp-ntz-type)
- [TIMESTAMP](https://docs.databricks.com/aws/en/sql/language-manual/data-types/timestamp-type)
- [from_utc_timestamp](https://docs.databricks.com/aws/en/sql/language-manual/functions/from_utc_timestamp)
- [BETWEEN](https://docs.databricks.com/aws/en/sql/language-manual/functions/between)

#Databricks #SQL #データウェアハウス #データモデリング #タイムゾーン
