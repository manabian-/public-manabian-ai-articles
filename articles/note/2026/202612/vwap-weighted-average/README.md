# 平均110が116になる理由と、価格欠損の落とし穴。Databricks SQL で VWAP を計算する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。Databricks での実行と結果の照合も生成AIが担当しました。

## この記事の全体像

どの価格でどれだけ売買されたかを反映したいとき、取引ごとの価格を平均するだけでよいでしょうか。Databricks で3件の架空取引を集計すると、単純平均は110、出来高加重平均価格（VWAP）は116でした。さらに、価格が欠けた取引の出来高だけを残すと、唯一観測できた価格が300でも計算結果は100になりました。

![銘柄Aの単純平均は110、出来高で重み付けした平均は116です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/vwap-weighted-average/images/01-overview.png)

銘柄Aの単純平均は110、出来高で重み付けした平均は116です。

## 1件に同じ重みを置くか、1単位に同じ重みを置くか

銘柄Aが100、110、120で1回ずつ売買されたとします。3件の約定価格を平均すると、合計330を3で割って110です。

ところが、買われた数量が順に10、20、70なら、100単位のうち70単位は120で取引されています。売買金額をすべて足し、総出来高で割るとどうなるでしょうか。

```text
100 × 10 = 1,000
110 × 20 = 2,200
120 × 70 = 8,400
合計 11,600 ÷ 100 = 116
```

これが今回計算する VWAP です。高い価格での取引に数量が偏った分、単純平均より6だけ高くなりました。

## 7件のデータで試す

2026年12月30日（日本時間）に AWS 版 Databricks の Serverless Notebook Job から Spark SQL を実行しました。Spark が返したバージョンは 4.2.0 で、Databricks Runtime の版番号は未確認です。公式の TRY_DIVIDE の適用範囲は Databricks SQL と Runtime 10.4 LTS 以降です。検証用のジョブは専用カタログの作成・削除権限を使用しました。記事の手順は一時ビューを作成できる環境で試せます。

同じ日の取引だけを使い、時刻をゼロ埋めの時分でそろえました。Aは通常の取引、Bは出来高がすべてゼロ、Cは2件目の価格が不明です。空のセッションで SQL を順に試します。通常のゼロ除算と DECFLOAT のエラー例は一括実行から外し、個別に実行してください。途中で止まっても、最後に同じセッションで DROP VIEW を実行します。

```sql
CREATE TEMP VIEW codex_validation_vwap_input AS
SELECT * FROM VALUES
    (1, 'A', '09:00', 100, 10),
    (2, 'A', '09:01', 110, 20),
    (3, 'A', '09:02', 120, 70),
    (4, 'B', '09:00', 200,  0),
    (5, 'B', '09:01', 220,  0),
    (6, 'C', '09:00', 300, 10),
    (7, 'C', '09:01', NULL, 20)
AS t(trade_id, symbol, tm, price, volume);
```

次の集計で、naive は全出来高を使い、vwap は価格のある行に分子と分母をそろえます。今回は出来高がすべて既知で、負の値がない前提です。

```sql
SELECT symbol, COUNT(*) AS n, AVG(price) AS simple_avg,
    SUM(price * volume) AS notional, SUM(volume) AS qty,
    TRY_DIVIDE(SUM(price * volume), SUM(volume)) AS naive,
    SUM(volume) FILTER (WHERE price IS NOT NULL) AS priced_qty,
    TRY_DIVIDE(SUM(price * volume) FILTER (WHERE price IS NOT NULL),
        SUM(volume) FILTER (WHERE price IS NOT NULL)) AS vwap
FROM codex_validation_vwap_input
GROUP BY symbol
ORDER BY symbol;
```

![銘柄と計算方法 / 手計算 / 実測。A の単純平均 / 330 ÷ 3 / 110。A の VWAP / 11,600 ÷ 100 / 116。B の VWAP / 0 ÷ 0 で未定義 / NULL。C の全出来高を使用 / 3,000 ÷ 30 / 100。C の価格ありに限定 / 3,000 ÷ 10 / 300](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/vwap-weighted-average/images/02-table.png)

## 銘柄Cはなぜ、観測した価格を下回るのか

公式仕様では SUM は NULL を集計から除きます。Cの2件目は価格が NULL なので、価格と数量の積も NULL です。分子は1件目の3,000だけになります。一方、数量20は記録されています。条件のない SUM(volume) は1件目の10に20を足すので、分母だけが30まで増えます。

TRY_DIVIDE が扱うゼロ除算はここでは起きません。100という値が返るため、VWAP の計算結果だけを NULL 監視しても気づけません。入力の価格が欠けた件数や、総出来高と有効出来高の差も確認します。

観測済みの価格に限定すれば300ですが、全30単位のうち価格が分かるのは10単位だけです。全取引の VWAP は確定できません。ダッシュボードなら、価格が分かる数量と総数量を金額のそばに併記すると、この区別がつきます。欠損行だけを抽出した追加試験では、金額合計、有効出来高、VWAP はすべて NULL でした。

## 累積 VWAP では割る前に二つの合計を更新する

Aについて、先頭から現在の取引までの累計を分子と分母で別々に求めます。

```sql
SELECT trade_id, tm, SUM(price * volume) OVER w AS gross,
    SUM(volume) OVER w AS qty,
    TRY_DIVIDE(SUM(price * volume) OVER w, SUM(volume) OVER w) AS vwap
FROM codex_validation_vwap_input
WHERE symbol = 'A'
WINDOW w AS (
    ORDER BY tm, trade_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
ORDER BY tm, trade_id;
```

![時刻 / 手計算 / 実測（小数6桁まで）。09:00 / 1,000 ÷ 10 / 100。09:01 / 3,200 ÷ 30 / 106.666667。09:02 / 11,600 ÷ 100 / 116](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/vwap-weighted-average/images/03-table.png)

最後の値が、先ほどの銘柄単位の集計と一致しました。この SQL は価格欠損のないAに限定しています。銘柄を増やすときは銘柄ごとに、日をまたいで日次の値を出すときは取引日ごとにも PARTITION BY で区切ります。

価格の欠損があるときは、累積の分母も価格が分かる行の数量に絞ります。銘柄Cの2行で、別途 SQL Warehouse から次の式を試しました。w は上の SQL と同じ定義です。

```sql
TRY_DIVIDE(
    SUM(price * volume) OVER w,
    SUM(CASE WHEN price IS NOT NULL THEN volume END) OVER w
)
```

上の累積クエリで対象をCに替え、計算式を比較すると、全出来高を使った結果は300から100に下がり、価格のある行に限定すると300のままでした。

## 同じ時刻の2件を一緒に数えるか

09:01に価格80、出来高10の取引をもう1件加えました。時刻の値を基準にする RANGE と、1行ずつ進める ROWS を比べます。

```sql
WITH trades AS (
    SELECT trade_id, tm, price, volume
    FROM codex_validation_vwap_input WHERE symbol = 'A'
    UNION ALL SELECT 8, '09:01', 80, 10
)
SELECT tm, trade_id,
    TRY_DIVIDE(SUM(price * volume) OVER w, SUM(volume) OVER w) AS per_trade,
    TRY_DIVIDE(SUM(price * volume) OVER r, SUM(volume) OVER r) AS per_time
FROM trades
WINDOW w AS (
    ORDER BY tm, trade_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
),
r AS (
    ORDER BY tm
    RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
ORDER BY tm, trade_id;
```

![時刻と取引ID / ROWS の実測 / RANGE の実測。09:00、1 / 100 / 100。09:01、2 / 106.666667 / 100。09:01、8 / 100 / 100。09:02、3 / 112.727273 / 112.727273](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/vwap-weighted-average/images/04-table.png)

追加取引で売買金額は800増え、09:01までの累計は4,000 ÷ 40 = 100です。時刻だけで区切る RANGE は09:01の両行にこの値を返しました。一方、ROWS では時刻に続けて一意な取引IDを指定し、ID 2の次にID 8を処理しました。ここでは集計範囲と並べ替えキーの両方を意図的に変えています。

取引IDで順番が決まっても、それが実際の約定順を示すとは限りません。実際の順番に意味があるなら、その順を保証する連番などを使います。

## 出来高ゼロと、ゼロ除算の扱い

Bは価格200と220があっても、出来高の合計がゼロです。単純平均は210ですが、VWAPは未定義です。型をそろえたゼロ除算を次のように試しました。

```sql
WITH b AS (
    SELECT CAST(SUM(price * volume) AS INT) AS x,
        CAST(SUM(volume) AS INT) AS y
    FROM codex_validation_vwap_input WHERE symbol = 'B'
)
SELECT TYPEOF(x) AS arg_type, TYPEOF(TRY_DIVIDE(x, y)) AS result_type,
    TRY_DIVIDE(x, y) AS vwap, TRY_DIVIDE(CAST(1 AS INT), y) AS nonzero_num
FROM b;
```

通常の除算は別のセルで実行します。ここでは意図的にエラーになる例です。

```sql
WITH b AS (
    SELECT CAST(SUM(price * volume) AS INT) AS x,
        CAST(SUM(volume) AS INT) AS y
    FROM codex_validation_vwap_input WHERE symbol = 'B'
)
SELECT x / y AS vwap FROM b;
```

同じ式で INT の部分を DOUBLE と DECIMAL(18,2) にも置き換えました。いずれも期待したとおり、通常の 0 ÷ 0 で DIVIDE_BY_ZERO（SQLSTATE 22012）が発生し、TRY_DIVIDE では 0 ÷ 0 も 1 ÷ 0 も NULL が返りました。

![両引数の型 / TRY_DIVIDE の戻り値の型。INT / DOUBLE。DOUBLE / DOUBLE。DECIMAL(18,2) / DECIMAL(38,20)](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/vwap-weighted-average/images/05-table.png)

これらは合計後に明示的に型を変えた試験です。元のデータで集計前の価格と数量を掛けるときの桁あふれは防げません。運用時は単価や数量の上限に合わせて、掛け算の前から型を選ぶ必要があります。

今回読み取った spark.sql.ansi.enabled は true でした。公式には Runtime で false の場合、これらの型で通常除算でもゼロ除算時に NULL となります。設定は変更していません。

## DECFLOAT は別に確認する

2026年12月29日更新の公式仕様によると、DECFLOAT を含む数値のゼロ除算では TRY_DIVIDE でも無限大や NaN になり得ます。DECFLOAT は Databricks SQL と Runtime 19 以降を対象にしたベータ機能で、管理者によるプレビューの有効化が必要です。有効化の状態は確認していません。

以下は公式資料の型付きリテラルの書き方を使い、今回の両環境で構文エラーになった例です。

```sql
SELECT CAST(TRY_DIVIDE(DECFLOAT(16) '1', DECFLOAT(16) '0') AS STRING) AS one_zero,
    CAST(TRY_DIVIDE(DECFLOAT(16) '0', DECFLOAT(16) '0') AS STRING) AS zero_zero;
```

Notebook ではこの文が PARSE_SYNTAX_ERROR（SQLSTATE 42601）になりました。別の SQL Warehouse での追加試験では、CAST('1' AS DECIMAL(16, 0)) の型を取得できた一方、CAST('1' AS DECFLOAT(16)) の型取得と CAST 経由のゼロ除算はともに UNSUPPORTED_DATATYPE（SQLSTATE 0A000）でした。上のリテラルの式も構文エラーでした。どちらの環境でも DECFLOAT での計算結果は未確認で、利用できなかった原因は特定していません。

一時ビューの使用が終わったら、同じセッションで削除します。

```sql
DROP VIEW IF EXISTS codex_validation_vwap_input;
```

## 価格と一緒に残したい二つの数量

出来高ゼロのBは VWAP を計算できず、価格欠損のCは対象を絞れば計算できます。どちらも単純平均なら数値が出ます。今回のような取引の集計では、VWAP に総出来高と有効出来高を添えると、未定義の理由とどこまでの取引を集計できたかを追えます。

## 着想と公式資料

着想を得たのは2026年12月29日付の取引ダッシュボードの事例です。検証は架空データの集計ロジックに限定しています。事例の処理量や Lakehouse Real-Time の性能は未検証で、投資判断を目的としていません。

[着想となった Databricks Blog の取引ダッシュボード事例](https://www.databricks.com/blog/how-global-trading-firm-runs-real-time-dashboards-100x-more-data)

[TRY_DIVIDE の仕様](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_divide)

[通常除算と ANSI の設定](https://docs.databricks.com/aws/en/sql/language-manual/functions/slashsign)

[DECFLOAT の提供条件](https://docs.databricks.com/aws/en/sql/language-manual/data-types/decfloat-type)

[AVG の仕様](https://docs.databricks.com/aws/en/sql/language-manual/functions/avg)

[SUM の仕様](https://docs.databricks.com/aws/en/sql/language-manual/functions/sum)

[ROWS と RANGE の仕様](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-window-functions-frame)

#Databricks #SQL #VWAP #加重平均 #データ分析
