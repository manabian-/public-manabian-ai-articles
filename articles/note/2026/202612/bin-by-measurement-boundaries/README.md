# Databricks SQL の BIN BY で不規則な計測データを時間帯別に按分する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL の `BIN BY` 句による計測区間の分割と消費量の按分を検証します。

[Databricks 公式ドキュメント　BIN BY 句](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-bin-by)

## この記事の全体像

23時58分から翌日0時3分までの消費量が50なら、どちらの日にいくら計上すればよいでしょうか。消費のペースが一定と仮定し、`BIN BY` で5分枠に分けると、前日に20、翌日に30が入りました。区間の重なりを秒数で計算した結果とも照合しました。

![Aの100を50ずつ、Bの50を20と30、Cの30を最後の枠に配分。5分別の合計は70、80、30。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/d49ccb1986880baadf2cc6109b2d0075734652bb/articles/note/2026/202612/bin-by-measurement-boundaries/images/01-overview.png)

開始時刻だけで振り分けると、0時5分からの5分間は0です。途中まで続くAとBを数えると、この枠が最も消費量の多い時間帯になります。

## 3件の計測が5行に分かれる

2026年12月1日、三つの機器がそれぞれ異なる区間の消費量を記録したとします。時刻にはタイムゾーンを持たない `TIMESTAMP_NTZ`、消費量には `DOUBLE` を使いました。公式仕様で配分列に指定できるのは FLOAT と DOUBLE です。数値末尾の D は DOUBLE 型を表します。

```sql
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('A', TIMESTAMP_NTZ '2026-12-01 00:00:00', TIMESTAMP_NTZ '2026-12-01 00:10:00', 100.0D),
        ('B', TIMESTAMP_NTZ '2026-12-01 00:03:00', TIMESTAMP_NTZ '2026-12-01 00:08:00', 50.0D),
        ('C', TIMESTAMP_NTZ '2026-12-01 00:10:00', TIMESTAMP_NTZ '2026-12-01 00:15:00', 30.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
```

| 枠の開始 | 機器 | 配分率 | 配分後の消費量 |
| --- | --- | --- | --- |
| 00:00 | A | 0.5 | 50 |
| 00:00 | B | 0.4 | 20 |
| 00:05 | A | 0.5 | 50 |
| 00:05 | B | 0.6 | 30 |
| 00:10 | C | 1 | 30 |

Bの計測は0時3分から8分までです。最初の枠と重なるのは2分なので、50 × 2 ÷ 5 で20。残る3分に30が入ります。Aは0時10分に終わるため、終了時刻を含まない仕様どおり、0時10分の枠には現れませんでした。

`DISTRIBUTE UNIFORM (amount)` を指定すると、返ってくる `amount` はすでに按分済みです。ここで配分率をもう一度掛けると、Bの合計は20 × 0.4 ＋ 30 × 0.6 で26に減ってしまいます。

## 総量と時間帯別の値を両方調べる

先ほどの `WITH readings ... AS (...)` を残し、`SELECT` 以降を次のように書き換えます。

```sql
SELECT bin_start, sum(amount) AS total, sum(sum(amount)) OVER () AS overall
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
GROUP BY bin_start
ORDER BY bin_start;
```

| 枠の開始 | 開始時刻だけで集計 | 重複秒数で検算 | BIN BY の実測 |
| --- | --- | --- | --- |
| 00:00 | 150 | 70 | 70 |
| 00:05 | 0 | 80 | 80 |
| 00:10 | 30 | 30 | 30 |
| 合計 | 180 | 180 | 180 |

検算列は次節で求めた行別の値を枠ごとに足したものです。開始時刻を使う対照試験では、3枠の時刻表に計測を左外部結合し、該当しない枠を0で埋めました。`BIN BY` 自体は重なる計測がない枠を生成しません。欠測と消費ゼロを区別したいときは、空の枠をどう扱うか先に決めておきます。

開始時刻で集計する対照SQLです。ここでは消費量がすべて分かっていると仮定しました。すべての消費量がNULLの枠でも、次の式では0に置き換わる点に注意してください。これは式からの考察で、消費量自体がNULLの入力は未検証です。

```sql
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('A', TIMESTAMP_NTZ '2026-12-01 00:00:00', TIMESTAMP_NTZ '2026-12-01 00:10:00', 100.0D),
        ('B', TIMESTAMP_NTZ '2026-12-01 00:03:00', TIMESTAMP_NTZ '2026-12-01 00:08:00', 50.0D),
        ('C', TIMESTAMP_NTZ '2026-12-01 00:10:00', TIMESTAMP_NTZ '2026-12-01 00:15:00', 30.0D)
),
slots(t) AS (
    VALUES
        (TIMESTAMP_NTZ '2026-12-01 00:00:00'),
        (TIMESTAMP_NTZ '2026-12-01 00:05:00'),
        (TIMESTAMP_NTZ '2026-12-01 00:10:00')
)
SELECT t, coalesce(sum(amount), 0.0D) AS total
FROM slots LEFT JOIN readings
    ON start_ts >= t AND start_ts < t + INTERVAL '5' MINUTE
GROUP BY t
ORDER BY t;
```

## 重複秒数で独立に検算する

同じ入力で、各枠と計測が両方続いている時間を求めます。開始は遅い方を、終了は早い方を使います。

```sql
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('A', TIMESTAMP_NTZ '2026-12-01 00:00:00', TIMESTAMP_NTZ '2026-12-01 00:10:00', 100.0D),
        ('B', TIMESTAMP_NTZ '2026-12-01 00:03:00', TIMESTAMP_NTZ '2026-12-01 00:08:00', 50.0D),
        ('C', TIMESTAMP_NTZ '2026-12-01 00:10:00', TIMESTAMP_NTZ '2026-12-01 00:15:00', 30.0D)
),
slots(t) AS (
    VALUES
        (TIMESTAMP_NTZ '2026-12-01 00:00:00'),
        (TIMESTAMP_NTZ '2026-12-01 00:05:00'),
        (TIMESTAMP_NTZ '2026-12-01 00:10:00')
)
SELECT
    id, t,
    amount * timestampdiff(
        SECOND,
        greatest(start_ts, t),
        least(end_ts, t + INTERVAL '5' MINUTE)
    ) / timestampdiff(SECOND, start_ts, end_ts) AS allocated
FROM readings JOIN slots
    ON start_ts < t + INTERVAL '5' MINUTE AND end_ts > t
ORDER BY t, id;
```

5行を機器と枠の開始時刻で照合したところ、按分値の絶対差は最大0で、許容した 0.00000001 以内でした。この検算式は秒単位で表せる正の長さの区間用です。秒未満の長さや開始と終了が同じ行にはそのまま使えません。開始か終了がNULLの行も対象外です。結合条件を満たせず、検算側では行が落ちるためです。

## 日付の境界と枠の基準

日付をまたぐ計測を1件だけ試します。

```sql
WITH readings(id, start_ts, end_ts, amount) AS (
    VALUES
        ('D', TIMESTAMP_NTZ '2026-12-01 23:58:00', TIMESTAMP_NTZ '2026-12-02 00:03:00', 50.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM readings
BIN BY (
    RANGE start_ts TO end_ts
    BIN WIDTH INTERVAL '5' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
```

12月1日23時55分の枠に20、12月2日0時の枠に30が入りました。重複秒数での計算でも、50 × 120 ÷ 300 で20、50 × 180 ÷ 300 で30でした。ここからの日別集計に関する考察は、枠の開始時刻から導いたものです。日別集計のSQLは実行していません。

この条件で日別に集計するなら、元の開始日でまとめると全量50が前日に入ります。日付の境界が枠の境界と一致しているので、分割後の `bin_start` の日付で集計できます。

一方、Aだけを使い、`BIN WIDTH` と `DISTRIBUTE UNIFORM` の間に `ALIGN TO TIMESTAMP_NTZ '2026-12-01 00:02:00'` を挿入すると、枠の開始は11月30日23時57分、12月1日0時2分、0時7分になりました。按分値は順に20、50、30です。

0時2分は枠の区切りの基準です。枠はその前後に並び、0時2分より前の計測も残ります。Aの計測開始は12月1日0時です。**この条件で枠の開始日を使うと、12月1日の消費量20が11月30日に入ります。** 日別集計が目的なら、深夜0時で区切れるように枠を設定します。

## 区間の長さが0、終了が不明、時刻が逆転した場合

消費量を7に固定し、各入力を別々に実行しました。

| 開始 | 終了 | 実測 |
| --- | --- | --- |
| 00:05 | 00:05 | 00:05の枠に1行。比率1、消費量7 |
| 00:05 | NULL | 1行。枠の始端・終端、比率、消費量がすべてNULL |
| 00:10 | 00:05 | BIN_BY_INVALID_RANGE |

逆転した行と正常行の混在は未検証です。処理前に開始と終了の欠損、時刻の逆転を確認してください。終了が不明な行の消費量は、按分後の合計には加算されません。元の7を見失わないよう、集計前に終了時刻の欠損を別に数えるのが安全です。

## 何を按分できるか

この方法は、区間全体の消費量が分かり、時間に比例して分けられる場合に向きます。冒頭の50を実際には日付が変わってから一度に消費したなら、20と30は実態に合いません。検算で確かめられるのは均等配分の計算までです。

累積メーターの表示値をそのまま按分すると、過去の消費を繰り返し数えます。機器ごとに前回値との差を取り、リセットや欠測を処理してから区間の消費量を作ります。

## 実行条件と一次資料

2026年12月31日（日本時間）に AIが AWS 上の Databricks Serverless Jobs でSQLを実行し、結果を照合しました。ランタイムは19.19.x、Spark は4.2.0です。既存のジョブ実行権限で合成値だけを使い、業務テーブルの参照やテーブル作成、管理設定の変更は行っていません。

FLOAT 型、他のランタイム、SQL Warehouse での実行、夏時間の切り替え、性能は未検証です。日付の境界を扱うときは、時刻がどの地域のものかを確認してください。

公式の適用対象は Databricks SQL と Databricks Runtime 19 以降です。月別リリースノートの提供案内は2026年12月15日付で、ページ更新は12月29日です。確認した資料には、この機能のGA・Previewの区別は明記されていませんでした。

[Databricks 公式　BIN BY 句の構文と制約（2026年12月23日更新）](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-bin-by)

[Databricks 公式　2026年12月のリリースノート](https://docs.databricks.com/aws/en/release-notes/product/2026/december)

#Databricks #SQL #時系列データ #データ分析 #データエンジニアリング
