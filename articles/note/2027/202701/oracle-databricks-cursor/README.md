# Oracle Database から Databricks へ　カーソル処理は移行の壁になるか？ 1,000件で性能を検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Oracle Database のカーソル FOR LOOP に相当する処理を Databricks SQL の FOR 文で実装し、一括集計する SQL と比較します。

[Oracle Database 19c｜Cursor FOR LOOP Statement](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/cursor-FOR-LOOP-statement.html)

[Databricks on AWS｜FOR statement](https://docs.databricks.com/aws/en/sql/language-manual/control-flow/for-stmt)

## この記事の全体像

Oracle Database のカーソル処理を Databricks に移すとき、1行ずつ加算する FOR 文と一括集計の SQL で、処理時間はどれほど変わるでしょうか。Databricks Free Edition で1,000件を各3回測ると、FOR 文の所要時間の中央値は一括集計の**約300倍**でした。件数と金額はどちらも一致しました。

![Databricks Free Edition で1,000件を集計。FOR 文の所要時間は COUNT と SUM を使った一括集計の約300倍](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/115d8452d93821f1e001ca2a91f6899089c84dce/articles/note/2027/202701/oracle-databricks-cursor/images/01-overview.png)
倍率は Databricks 上で実行した2方式の比較です。Oracle Database 側の性能は測っていません。

## 月末の売上集計を例にした移行前のコード

月末に売上明細を読み、件数と合計金額を後続のバッチに渡す処理を例にします。Oracle Database の PL/SQL で、カーソル FOR LOOP の中に次のような処理があるとします。

```sql
FOR item IN (SELECT amount FROM sales) LOOP
    n := n + 1;
    total := total + item.amount;
END LOOP;
```

これは説明用の抜粋で、Oracle Database では実行していません。移行前に、後続処理が各行の途中経過を使うかを確認します。今回は最後の件数と合計だけが必要なので、一括集計に置き換えて比較できます。

## 事前準備　1,000件の売上明細を作成

2026年12月31日に Databricks Free Edition のサーバーレスノートブック（Spark 4.2.0）で、ID が0から999までの Delta テーブルを作成しました。金額は ID に1を足した値です。

以下の SQL は、実測時のテーブル名を `cursor_demo_sales` にそろえ、使わない列を省いた再現例です。簡略版は未実行です。書き込み可能な検証用スキーマで、CREATE と SELECT を別々の SQL セルで実行します。

```sql
CREATE TABLE cursor_demo_sales
USING DELTA AS
SELECT id FROM range(1000);
```

```sql
SELECT COUNT(*), SUM(id + 1)
FROM cursor_demo_sales;
```

![事前確認の出力。件数1,000、金額合計500,500](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/115d8452d93821f1e001ca2a91f6899089c84dce/articles/note/2027/202701/oracle-databricks-cursor/images/02-base.png)
実測時のノートブックで、事前確認の結果を件数、金額合計の順に表示した部分です。

## 条件1　COUNT と SUM で一括集計する

```sql
SELECT
    COUNT(*) AS n,
    SUM(id + 1) AS total
FROM cursor_demo_sales
WHERE id < 1000;
```

3回とも、件数は1,000、合計金額は500,500でした。この方式の所要時間の中央値を比較の基準にしました。

## 条件2　カーソルと同じように FOR 文で1行ずつ加算する

```sql
BEGIN
    DECLARE n BIGINT DEFAULT 0;
    DECLARE total BIGINT DEFAULT 0;
    FOR item AS
        SELECT id + 1 AS amount
        FROM cursor_demo_sales
        WHERE id < 1000
    DO
        SET n = n + 1,
            total = total + item.amount;
    END FOR;
    SELECT n, total;
END
```

こちらも3回とも同じ件数と合計金額が返りました。一方、所要時間の中央値は一括集計の約300倍でした。今回の FOR 文は1階層です。顧客ごとに注文を検索するような入れ子の処理は、この比較には含めていません。

## 件数の更新や金額の加算を省くとどうなるか

条件2の SET 文を次の1行に変えて、金額だけを加算しました。

```sql
SET total = total + item.amount;
```

合計金額は3回とも500,500でした。件数も更新した場合に比べて、所要時間が短くなる回と長くなる回がありました。更新する変数を減らしても、安定した短縮は見られませんでした。

次に、条件2の FOR 文から END FOR までを次のコードに置き換え、加算せずに次の行に進むようにしました。

```sql
scan_rows: FOR item AS
    SELECT id + 1 AS amount
    FROM cursor_demo_sales
    WHERE id < 1000
DO
    ITERATE scan_rows;
END FOR;
```

3回とも、件数と金額を更新する場合より短くなりました。それでも、所要時間は一括集計を大きく上回りました。Databricks 内部で時間を要した処理までは特定していません。

## 6方式の測定条件

![集合 SQL、FOR 文の4パターン、Python の計6方式で処理を比較](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/115d8452d93821f1e001ca2a91f6899089c84dce/articles/note/2027/202701/oracle-databricks-cursor/images/03-methods.png)
行ごとに SELECT で金額を返す方式と、Python で一括取得後に加算する方式も含め、計18回測定しました。

6方式を1巡とし、実行順を変えて3巡しました。各巡の本計測前に全件の件数と合計を確認し、先頭5件で各方式を予備実行しました。キャッシュは消去していません。

SQL の計測部分は次のとおりです。変数 `sql` には、条件2なら BEGIN から END までの全文を入れます。Python からの `spark.sql()` 呼び出しは、1回の計測につき1回です。

```python
from time import perf_counter_ns
start = perf_counter_ns()
rows = spark.sql(sql).collect()
fetched = perf_counter_ns()
```

SQL の所要時間は `fetched - start` で求めました。Python で加算する方式は、全件の取得後に件数と合計を求めるループまで含めて測りました。大量データでの `collect()` はドライバーのメモリを使い切るおそれがあります。

## 移行前に月末のデータ量で試す

今回のように、後続のバッチが件数と合計だけを使うなら、まず COUNT と SUM への置き換えを検討できます。金額に NULL がある場合は注意が必要です。単純な加算では一度 NULL を足すと合計が NULL のままになりますが、SUM は NULL を除いて集計します。

**今回の1,000件は小規模な合成データです。** 本番の所要時間を今回の倍率から見積もるのは避けてください。移行先で使う予定のコンピュートで、通常日と月末のそれぞれについて、実際の明細件数とデータ容量に合わせて測ってください。

顧客、注文、明細の順にカーソルが入れ子になっている場合は、明細の総数が同じでも、注文数によって内側の検索回数が変わります。顧客ごとの注文数や、一部の注文に明細が集中する状況も再現しましょう。

最後に、移行元と件数や金額が一致することに加えて、月末でも後続バッチの開始時刻に間に合うかを確認してください。

## 参考資料

[Oracle Database 19c｜Cursor FOR LOOP Statement](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/cursor-FOR-LOOP-statement.html)

[Databricks on AWS｜FOR statement](https://docs.databricks.com/aws/en/sql/language-manual/control-flow/for-stmt)

[Databricks Free Edition の制限](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)

#OracleDatabase #Databricks #データベース移行 #SQL #性能検証
