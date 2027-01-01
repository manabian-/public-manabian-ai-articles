# Databricks SQL の移動集計で結果が変わる理由！ROWS と RANGE の境界条件を検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

売上明細に同じ日付が2件あり、売上のない日もあるとき、直近3日間の合計をどう書けばよいでしょうか。Databricks SQL のウィンドウ関数で、集計に含める明細を比較しました。

[Databricks 公式ドキュメント｜Window frame clause](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-window-functions-frame)

## この記事の全体像

7日目の売上は50で、5日目と6日目に明細はありません。直近3行を集める `ROWS` では2日目と4日目の明細も入り、合計は **120** でした。日付を基準に当日と前2日を選ぶ `RANGE` では、7日目の **50** だけが残りました。

![2日目の先頭明細では ROWS が30、RANGE が60。7日目では ROWS が120、RANGE が50](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/35d32d10a46b1c099a0ddf593a49e62ccfc7f8eb/articles/note/2027/202701/rows-range-gaps/images/01-overview.png)

日付を基準にすると、同じ日の全明細が集計対象になります。日ごとに1行だけ表示したい場合は、先に日別の売上を求めます。

## 同じ5件から直近3行と直近3日間を求める

2027年1月1日（日本時間）に AI エージェントが AWS 版 Databricks の Serverless SQL Warehouse で実行しました。`current_version().dbsql_version` は 2026.49 です。既存のウェアハウスでクエリを実行できる権限（CAN USE など）があれば、次の SQL はテーブルを作成せずに試せます。

`day_no` は初日を1として暦日ごとに1増える日番号です。売上のない日は欠番になります。同日内では一意な `id` の小さい順に取引したと仮定します。

### A　直近3行に含まれる金額

```sql
WITH sales(id, day_no, amount) AS (
    VALUES (1, 1, 10), (2, 2, 20), (3, 2, 30), (4, 4, 40), (5, 7, 50)
)
SELECT id, day_no, amount,
    SUM(amount) OVER (
        ORDER BY day_no, id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_sum
FROM sales
ORDER BY id;
```

`2 PRECEDING` は2行前を指します。現在行までを含めて最大3行です。先頭の明細には過去の行がないので、合計は10です。

### B　直近3日間に含まれる金額

```sql
WITH sales(id, day_no, amount) AS (
    VALUES (1, 1, 10), (2, 2, 20), (3, 2, 30), (4, 4, 40), (5, 7, 50)
)
SELECT id, day_no, amount,
    SUM(amount) OVER (
        ORDER BY day_no
        RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_sum
FROM sales
ORDER BY id;
```

公式仕様では、`RANGE` のオフセットをソート式の値に対して適用します。ここでは日番号を昇順に並べたので、日番号を d とすると d − 2 以上、d 以下が対象です。外側の `ORDER BY id` は結果の表示順だけを決めます。

| id | 日 | 金額 | A 手計算 | A 実測 | B 手計算 | B 実測 |
|---|---|---|---|---|---|---|
| 1 | 1 | 10 | 10 | 10 | 10 | 10 |
| 2 | 2 | 20 | 10 + 20 | 30 | 10 + 20 + 30 | 60 |
| 3 | 2 | 30 | 10 + 20 + 30 | 60 | 10 + 20 + 30 | 60 |
| 4 | 4 | 40 | 20 + 30 + 40 | 90 | 20 + 30 + 40 | 90 |
| 5 | 7 | 50 | 30 + 40 + 50 | 120 | 50 | 50 |

全行で手計算と一致しました。id 2 では、B に同日の id 3 も含まれます。取引時点までの直近3日間の合計を表示する画面で日付だけを基準にすると、後の取引まで含めてしまいます。一方、4日目は範囲の下限である2日目が含まれ、両方式とも90になりました。

## C　日別のグラフには1日1行を返す

B の2日目には合計60が2行あります。これをグラフ側で日別に足すと120になります。日ごとの合計から移動集計を作ると、同じ日の値を二重に足さずに済みます。

```sql
WITH sales(id, day_no, amount) AS (
    VALUES (1, 1, 10), (2, 2, 20), (3, 2, 30), (4, 4, 40), (5, 7, 50)
), daily AS (
    SELECT day_no, SUM(amount) AS amount
    FROM sales
    GROUP BY day_no
)
SELECT day_no, amount,
    SUM(amount) OVER (
        ORDER BY day_no
        RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_sum
FROM daily
ORDER BY day_no;
```

| 日番号 | 日別の金額 | 直近3日間の手計算 | 実測 |
|---|---|---|---|
| 1 | 10 | 10 | 10 |
| 2 | 50 | 10 + 50 | 60 |
| 4 | 40 | 50 + 40 | 90 |
| 7 | 50 | 50 | 50 |

移動合計を複数日にわたって足すと、期間が重なる分の売上を重複して数えます。

日別にまとめても、日番号の欠番は残ります。3日目にも集計値を表示するなら、カレンダーの日付に日別集計を左外部結合し、売上がないと確定した日の金額を0で補ってから移動集計します。この補完処理は今回の検証対象外です。

## D　RANGE に id を加えるとどうなるか

B のウィンドウ内を次のように変えると、予想どおり `DATATYPE_MISMATCH.RANGE_FRAME_MULTI_ORDER` で失敗しました。

```sql
ORDER BY day_no, id
RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
```

このように有限の幅を指定する `RANGE` では、基準にする式を1つにします。

### ROWS では同日内の順序も指定する

A で `ORDER BY day_no` だけを使うと同日内の順序が確定しません。対照試験として、A のウィンドウ内を `ORDER BY day_no, id DESC` に変えました。7日目の合計は、2日目の最後の明細が30から20に替わって **110** になりました。明示した順序の違いを測った結果です。同じ SQL を再実行して順序が入れ替わる現象までは確認していません。

## E　DATE 型で暦日を指定する

```sql
WITH sales(id, day_no, amount) AS (
    VALUES (1, 1, 10), (2, 2, 20), (3, 2, 30), (4, 4, 40), (5, 7, 50)
), dated AS (
    SELECT id, date_add(DATE '2027-01-01', day_no - 1) AS dt, amount
    FROM sales
)
SELECT id, dt, amount,
    SUM(amount) OVER (
        ORDER BY dt
        RANGE BETWEEN INTERVAL 2 DAYS PRECEDING AND CURRENT ROW
    ) AS rolling_sum
FROM dated
ORDER BY id;
```

id 順の実測値は 10、60、60、90、50 で、B と一致しました。1月7日の下限は1月5日です。今回は DATE 型で暦日を扱いました。時刻を含む直近72時間の集計は試していません。

## どの集計を選ぶか

取引を1件処理するごとに過去の2件を含めるなら、取引順が一意になるキーと `ROWS` を使います。当日を含む3日間の売上を各明細に添えるなら、DATE 型の日付に `RANGE` を適用します。日別グラフにするなら、C のように先に日別にまとめてから同じ期間を指定します。C は日番号で試し、E は DATE 型で明細ごとに試しました。

同日内の後続取引を除いて直近3日間を集計したい場合、A は日数を制限せず、B は当日分をすべて含むので、どちらもそのままでは使えません。この要件向けの SQL は今回試していません。

## 参考資料

2027年1月1日参照。以下は文書の更新日です。

- [Window frame clause](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-window-functions-frame)（2026年12月23日）
- [SQL warehouse ACLs](https://docs.databricks.com/aws/en/security/auth/access-control)（2026年12月23日）

#Databricks #SQL #ウィンドウ関数 #移動集計 #データ分析
