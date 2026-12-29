# 10時50分からの売上をどう分ける？ Databricks SQL の BIN BY で30分ごとに配分する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks で実行した結果をもとに執筆しました。Claude Code による技術査読は未完了です。

10時50分から11時20分までの利用料金が300だったとします。30分ごとに売上を集計するとき、この300をどこに入れますか。

利用開始の時点で全額を計上するなら、10時30分の枠に300が入ります。一方、利用した時間に応じて配分するなら、11時までの10分に100、残りの20分に200です。Databricks SQL の `BIN BY` で後者を試すと、3件の売上合計は1200のまま、売上が最も大きい時間帯が30分ずれました。

## 3件の利用を30分の枠に分ける

2026年12月29日、AWS の Databricks Serverless Notebook Job で SQL を実行しました。Spark は 4.2.0、Runtime の表示は `19.19.x-aarch64-photon-scala2.13` でした。公式資料の対象は Databricks SQL と Databricks Runtime 19 以上です。SQL Warehouse では試していません。

一時ビューを作れる環境で、同名のオブジェクトがない新しいセッションを使い、次の SQL を順に実行します。時刻はタイムゾーンを持たない `TIMESTAMP_NTZ` にそろえ、金額は末尾の D で `DOUBLE` にします。いずれも架空の値です。

```sql
CREATE TEMP VIEW bin_sales_30m (id, start_at, end_at, amount) AS
VALUES
    ('A', TIMESTAMP_NTZ '2026-12-01 10:00:00', TIMESTAMP_NTZ '2026-12-01 11:00:00', 600.0D),
    ('B', TIMESTAMP_NTZ '2026-12-01 10:15:00', TIMESTAMP_NTZ '2026-12-01 10:45:00', 300.0D),
    ('C', TIMESTAMP_NTZ '2026-12-01 10:50:00', TIMESTAMP_NTZ '2026-12-01 11:20:00', 300.0D);
```

```sql
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM bin_sales_30m
BIN BY (
    RANGE start_at TO end_at
    BIN WIDTH INTERVAL '30' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
```

`BIN BY` は元の行と重なった時間枠ごとに行を返します。開始は含み、終了は含みません。A は11時ちょうどに終わるので、11時開始の行は出ませんでした。

![時間枠 / ID / 配分率 / 配分後の金額](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/bin-by-time-allocation/images/table-01.png)

表では `bin_distribute_ratio` を分数で示しました。分母は元の行の長さです。B は15分ずつ重なるため、30分間の金額300を半分ずつ受け持ちます。

見落としやすいのは、**結果の amount にはすでに配分率が掛かっている**ことです。ここで金額にもう一度配分率を掛けると過少計上になります。

## 総額だけでは違いが見えない

```sql
SELECT bin_start, SUM(amount) AS sales, SUM(SUM(amount)) OVER () AS total
FROM bin_sales_30m
BIN BY (
    RANGE start_at TO end_at
    BIN WIDTH INTERVAL '30' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
GROUP BY bin_start
ORDER BY bin_start;
```

`BIN BY` 自体は集計しないので、時間枠ごとに `SUM` を取ります。全体の合計もウィンドウ関数で確認しました。

![開始時刻 / 均等配分の期待値 / BIN BY 実測 / 開始時に全額計上した実測](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/bin-by-time-allocation/images/table-02.png)

合計は両方とも1200ですが、ピークは10時から10時30分へ移ります。元の売上合計と照らし合わせるだけでは、どの時間帯に売上を付けたかまでは確認できません。

利用が一つも重ならない枠は `BIN BY` の結果に現れません。空き時間もゼロとして表示したいときは、時間枠の一覧を別に用意し、そこに集計結果を左外部結合する方法があります。

対照実験には次の SQL を使いました。開始時に全額を計上した値と、重なる秒数から直接求めた値を並べています。ここではすべての利用時間が正で、秒未満の端数はありません。

```sql
WITH slots AS (
    SELECT t, t + INTERVAL '30' MINUTE AS u
    FROM VALUES
        (TIMESTAMP_NTZ '2026-12-01 10:00:00'),
        (TIMESTAMP_NTZ '2026-12-01 10:30:00'),
        (TIMESTAMP_NTZ '2026-12-01 11:00:00') AS s(t)
)
SELECT
    t,
    SUM(IF(start_at >= t AND start_at < u, amount, 0)) AS at_start,
    SUM(amount * GREATEST(0, timestampdiff(SECOND, GREATEST(t, start_at), LEAST(u, end_at)))
        / timestampdiff(SECOND, start_at, end_at)) AS by_duration
FROM bin_sales_30m CROSS JOIN slots
GROUP BY t
ORDER BY t;
```

重なる秒数から計算した結果も450、550、200でした。浮動小数点の比較には絶対誤差 0.000000001 以内を使いました。

## 10時15分を起点にしたらどうなるか

```sql
SELECT bin_start, SUM(amount) AS sales, SUM(SUM(amount)) OVER () AS total
FROM bin_sales_30m
BIN BY (
    RANGE start_at TO end_at
    BIN WIDTH INTERVAL '30' MINUTE
    ALIGN TO TIMESTAMP_NTZ '2026-12-01 10:15:00'
    DISTRIBUTE UNIFORM (amount)
)
GROUP BY bin_start
ORDER BY bin_start;
```

時間枠の始まりは9時45分、10時15分、10時45分、11時15分になり、金額は順に150、600、400、50でした。最後の50は C の残り5分に当たります。

`ALIGN TO` は集計の開始時刻を指定する条件ではありません。指定した時刻の前にも同じ幅で枠が続くため、10時からの15分も最初の枠に入ります。

## 長さゼロ、時刻の欠落、逆転は別々に扱う

```sql
WITH edges(id, start_at, end_at, amount) AS (
    VALUES
        ('zero', TIMESTAMP_NTZ '2026-12-01 10:30:00', TIMESTAMP_NTZ '2026-12-01 10:30:00', 100.0D),
        ('no_start', NULL, TIMESTAMP_NTZ '2026-12-01 10:30:00', 100.0D),
        ('no_end', TIMESTAMP_NTZ '2026-12-01 10:30:00', NULL, 100.0D)
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM edges
BIN BY (
    RANGE start_at TO end_at
    BIN WIDTH INTERVAL '30' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
```

開始と終了が10時30分で同じ場合、10時30分から11時の枠に1行が返り、配分率は1、金額は100でした。開始か終了の片方が NULL の場合も1行ずつ返りましたが、枠の両端と配分率、金額がすべて NULL になりました。

時刻が欠けても行は残るので、件数だけを確認していると、SUM の対象から金額が抜けたことを見逃します。

開始と終了を逆にした A では、公式仕様どおり `BIN_BY_INVALID_RANGE` エラーになりました。エラーを再現するときは次の文だけを個別に実行してください。

```sql
WITH reversed_range AS (
    SELECT id, end_at AS start_at, start_at AS end_at, amount
    FROM bin_sales_30m WHERE id = 'A'
)
SELECT id, bin_start, bin_end, bin_distribute_ratio, amount
FROM reversed_range
BIN BY (
    RANGE start_at TO end_at
    BIN WIDTH INTERVAL '30' MINUTE
    DISTRIBUTE UNIFORM (amount)
)
ORDER BY bin_start, id;
```

最後に、この手順で作った一時ビューを削除します。

```sql
DROP VIEW bin_sales_30m;
```

## 売上を時間で割ってよいか

時間単価が一定のサービスなら、利用時間に比例させる考え方が使えます。一方、入場料と従量料金が混在する場合、両方をまとめて均等配分すると、入場した瞬間に発生する金額まで別の枠へ移ります。先に料金の内訳を分けたいところです。

累積メーター値は期間中の増分に直します。最大値やパーセンタイルのように分割できない量も均等配分には向きません。

今回確認したのは合成データの配分です。実際の売上の発生時刻や会計上の計上ルール、通貨の端数処理は検証していません。まず、何を時間に比例させてよいかを決めてから使うと、集計結果の意味を説明しやすくなります。

## 参考資料

[Databricks 2026年12月のリリースノート](https://docs.databricks.com/aws/en/release-notes/product/2026/december#bin-by-clause-aligns-time-ranges-to-fixed-width-time-bins)

[BIN BY clause](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-bin-by)

#Databricks #SQL #データ分析 #時系列データ #データエンジニアリング
