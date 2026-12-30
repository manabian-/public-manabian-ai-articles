---
permalink: /articles/note/2026/202612/data-quality-gate/
---

# 10行に違反が5件、不良率は40%？ Databricks SQL の count_if で後続処理を制御する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。生成AIが実機での検証と出力の照合も担当しました。

## この記事の全体像

注文10行を調べると、ルール違反は延べ5件、不良は4行でした。同じ行に違反が重なっているので、不良率を出すときは条件を OR でまとめてから数えます。さらに、判定が PASS の場合だけ後続の集計を実行できることを、Notebook と Lakeflow Jobs の両方で確かめました。

![10行のうち違反は延べ5件、不良は4行です。不良率40%で FAIL です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/data-quality-gate/images/01-overview.png)

10行のうち違反は延べ5件、不良は4行です。不良率40%で FAIL です。

## ジョブを開始してから、何を止めたいか

きっかけは、Databricks Answers の「新しいデータが品質チェックを通った場合だけジョブを動かすには」という質問です。ここではデータを受け取ってから品質を判定し、後続の集計を動かすか決めます。ジョブを起動するトリガーは変更していません。

2026年12月30日（日本時間）、AWS 版 Databricks の Serverless Notebook Job で SQL を実行しました。Spark は 4.2.0、ANSI モードは有効です。SQL は Notebook の spark.sql で実行しました。Databricks Runtime の正確な版は不明で、SQL Warehouse は未検証です。再現には Notebook を実行できる環境が必要です。後半では専用 Notebook の作成・削除と単発ジョブの実行、結果取得も行いました。

公式仕様では、`count_if` は条件が TRUE になる行数を BIGINT で返します。`try_divide` は Databricks SQL と Databricks Runtime 10.4 LTS 以降で利用できます。今回のように件数同士を割ると結果は DOUBLE で、分母が0なら NULL です。

## 1行を何回数えるか

顧客 ID の欠損、金額の欠損、負の金額を違反とし、金額0は正常と決めました。今回の判定基準は不良率5%以下を PASS、5%超20%以下を WARN、20%超を FAIL とします。入力がない場合は別枠の NO_DATA です。この基準は説明用です。今回は WARN でも後続を止めます。

```sql
WITH orders(row_id, order_id, customer_id, amount) AS (
    VALUES
        (1, 101, 'A', 1000),
        (2, 102, 'B', 2000),
        (3, 103, NULL, 3000),
        (4, 104, 'C', -500),
        (5, 105, 'D', NULL),
        (6, 106, 'E', 0),
        (7, 107, 'F', 1500),
        (8, 108, 'G', 2500),
        (9, 109, 'H', 1200),
        (10, 110, NULL, -100)
), counts AS (
    SELECT
        COUNT(*) AS n,
        COUNT_IF(customer_id IS NULL) AS no_customer,
        COUNT_IF(amount IS NULL) AS no_amount,
        COUNT_IF(amount < 0) AS negative,
        COUNT_IF(customer_id IS NULL OR amount IS NULL OR amount < 0) AS bad
    FROM orders
), ratios AS (
    SELECT *, TRY_DIVIDE(bad, n) AS rate
    FROM counts
)
SELECT *,
    n - bad AS good,
    TRY_DIVIDE(n - bad, n) AS good_rate,
    CASE
        WHEN n = 0 THEN 'NO_DATA'
        WHEN rate <= 0.05D THEN 'PASS'
        WHEN rate <= 0.20D THEN 'WARN'
        ELSE 'FAIL'
    END AS decision,
    CASE
        WHEN n = 0 THEN 'NO_DATA'
        WHEN bad * 100.0 <= n * 5.0 THEN 'PASS'
        WHEN bad * 100.0 <= n * 20.0 THEN 'WARN'
        ELSE 'FAIL'
    END AS exact_decision
FROM ratios
```

![指標 / 期待 / 実測。顧客 ID 欠損 / 2 / 2。金額欠損 / 1 / 1。負の金額 / 2 / 2。不良行数 / 4 / 4。正常行数 / 6 / 6。不良率 / 40% / 40%。正常率 / 60% / 60%。判定 / FAIL / FAIL](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/data-quality-gate/images/02-table.png)

不良は row_id が 3、4、5、10 の行です。10行目では顧客 ID が NULL で、金額が −100 です。ルールごとの集計なら欠損と負数に1件ずつ、行ごとの集計なら1行です。50%として報告すると、不良行の割合を10ポイント過大に伝えることになります。

## 非負の行が8行にならない理由

最初の SQL の orders を閉じる括弧までを残し、直後のカンマから末尾までを次の SELECT に置き換えます。

```sql
SELECT COUNT_IF(amount < 0) AS negative,
    COUNT_IF(amount >= 0) AS nonnegative,
    COUNT_IF(amount IS NULL) AS missing,
    COUNT(amount) AS present, COUNT(*) AS n
FROM orders
```

結果は左から 2、7、1、9、10。負数と非負を足しても9行です。5行目の NULL に対しては、`amount < 0` も `amount >= 0` も実際に NULL になりました。どちらも TRUE として数えられません。金額の欠損を検出するには IS NULL を独立して書きます。6行目の金額0は非負の7行に含まれます。

## 5%の境界でやってはいけない丸め方

range で行を作り、先頭から指定件数だけ金額を −1、残りを 1 にしました。たとえば100行で5件を不良にするには、冒頭の orders を次の形に差し替えます。

```sql
WITH orders AS (
    SELECT id AS row_id, 'A' AS customer_id,
        IF(id < 5, -1, 1) AS amount
    FROM range(100)
)
```

![不良行数 / 入力 / 期待 / 実測 / Notebook の後続。0 / 100 / PASS / PASS / 合計100。5 / 100 / PASS / PASS / 合計90。6 / 100 / WARN / WARN / 実行せず。20 / 100 / WARN / WARN / 実行せず。21 / 100 / FAIL / FAIL / 実行せず。100 / 100 / FAIL / FAIL / 実行せず。0 / 0 / NO_DATA / NO_DATA / 実行せず](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/data-quality-gate/images/03-table.png)

空入力では件数を集計する GROUP BY なしの SELECT が1行を返し、率は NULL でした。CASE で先に件数を見ないと、率の比較がすべて成立せず、今回の ELSE では FAIL に流れると考えられます。件数判定を外した形は実行していません。通常の `SELECT 0 / 0` は別に実行し、`DIVIDE_BY_ZERO` を確認しました。

さらに、1万行中501行と2,001行を不良にしました。未丸めの 0.0501 と 0.2001 はそれぞれ WARN と FAIL です。ところが、判定前に `ROUND(rate, 2)` を使うと 0.05 と 0.20 になり、PASS と WARN に変わりました。

Notebook と Jobs の分岐に使ったのは decision です。照合用の exact_decision は小数リテラルを使った掛け算で比較します。今回の全ケースで、未丸めの率による判定と同じでした。0.05D と 0.20D の D は DOUBLE を表します。検証した件数の範囲を超えて、浮動小数点で常に正しく判定できると保証するものではありません。実務では表示用の丸めを判定の後に置きます。

## Notebook で集計を実行する条件

次は試験した分岐の抜粋です。Notebook の Python セルで、変数 source に上の WITH orders の文字列を、変数 gate に最初の SQL の `, counts AS (` から末尾の `FROM ratios` までをカンマ込みの文字列として入れてください。

```python
row = spark.sql(source + gate).first().asDict()
if row["decision"] == "PASS":
    total = spark.sql(source + " SELECT SUM(amount) AS total FROM orders").first()[
        "total"
    ]
    print(total)
```

5件が不良でも、不良率5%を許容したので集計は動きました。合計は 95 − 5 で90です。不良行を取り除く処理は入れていません。後続に正常行だけを渡したい場合は、通過条件とは別に行の除外条件が必要です。

## Jobs でも後続タスクが止まるか

2026年12月30日、Jobs API の単発実行で、判定用1件、If/else 条件4件、集計用4件の計9タスクを用意しました。判定タスク check で SQL の判定文字列を `dbutils.jobs.taskValues.set(key=key, value=status)` で渡します。

<!-- {% raw %} -->

たとえばキー p の場合、条件タスクで `{{tasks.check.values.p}}` と文字列 PASS を EQUAL_TO で比較し、その結果が true のときだけ集計タスクが動くようにしました。集計側は同じ条件で合成入力を再生成しています。

単発実行のコンピュート種別と Spark の版は記録していません。次は送信した設定から p の依存関係を抜き出したものです。実行時には check と sum_p の notebook_task なども必要です。

```json
[
  {
    "task_key": "allow_p",
    "depends_on": [{"task_key": "check"}],
    "condition_task": {
      "left": "{{tasks.check.values.p}}",
      "op": "EQUAL_TO",
      "right": "PASS"
    }
  },
  {
    "task_key": "sum_p",
    "depends_on": [{"task_key": "allow_p", "outcome": "true"}]
  }
]
```

<!-- {% endraw %} -->

![入力 / check の出力 / 後続タスクの実測。5 / 100 / PASS / SUCCESS、合計90。6 / 100 / WARN / SKIPPED、EXCLUDED。21 / 100 / FAIL / SKIPPED、EXCLUDED。0 / 0 / NO_DATA / SKIPPED、EXCLUDED](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/data-quality-gate/images/04-table.png)

条件タスク自体は4件とも SUCCESS でした。条件の真偽を示す値は直接取得できなかったため、判定タスクの出力と後続タスクの状態を突き合わせました。実行全体の結果も SUCCESS です。ジョブの成功だけを監視すると、品質判定が FAIL でも気付きません。判定値と後続の状態も記録しておくと、処理しなかった理由を追えます。

今回は固定の合成データを使いました。ここでの WARN、FAIL はデータに対する判定で、Jobs の実行状態とは別に管理します。実際の取り込みでは、検査から集計までの間にデータが変わると、検査した行と処理する行が食い違います。対象バッチやテーブルのバージョンを固定できるかを確認してください。実データの到着、パイプラインの Expectations、通知や再実行の挙動は試していません。

## 着想となった質問

[Databricks Answers](https://answers.databricks.com/trigger-job-only-new-data-passes-quality-checks)

## 実装に使った公式仕様

[count_if](https://docs.databricks.com/aws/en/sql/language-manual/functions/count_if)

[NULL semantics](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-null-semantics)

[try_divide](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_divide)

[If/else](https://docs.databricks.com/aws/en/jobs/if-else)

[Task values](https://docs.databricks.com/aws/en/jobs/task-values)

[Jobs API](https://docs.databricks.com/api/workspace/jobs/submit)

#Databricks #SQL #データ品質 #データエンジニアリング #LakeflowJobs
