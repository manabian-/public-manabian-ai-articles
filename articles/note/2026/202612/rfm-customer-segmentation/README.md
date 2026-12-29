# Databricks SQL で RFM 分析。注文数は合うのに売上が3,000多い理由

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks で実行した結果をもとに執筆しました。Claude Code による技術査読は未完了です。

注文 ID を重複なく数えたら、予定どおり6件。ところが、同じ SQL で合計した売上は15,200。正しい金額は12,200です。

差額の3,000は、2回届いた注文103の金額でした。`COUNT(DISTINCT order_id)` が重複を除くのは、その集計式の中だけです。隣にある `SUM(amount)` は2行分を足しています。

## 5人の顧客と8行の注文で試す

RFM 分析では、最後の購入から何日たったか（Recency）、何回買ったか（Frequency）、いくら使ったか（Monetary）を顧客ごとに調べます。今回は同じ注文が重複しても、回数と金額の両方が正しくなるように集計します。

2026年12月29日に AWS の Databricks Serverless Notebook Job で実行しました。Spark は 4.2.0、Runtime 表示は `19.19.x-aarch64-photon-scala2.13` です。検証用の架空の基準日は2026年12月31日。集計対象はこの基準日までのサンプル全期間です。金額はすべて同じ通貨とします。

一時ビューを作成できる新しいセッションで、次の SQL を順に実行できます。注文は本来1注文1行で、注文 ID は全顧客を通じて一意とします。D はキャンセルのみ、E は注文なしです。

```sql
CREATE OR REPLACE TEMP VIEW lab4_customers AS
SELECT * FROM VALUES ('A'), ('B'), ('C'), ('D'), ('E') AS t(customer);

CREATE OR REPLACE TEMP VIEW lab4_orders AS
SELECT * FROM VALUES
    ('A', 101, DATE'2026-12-01', 1000, 'completed'),
    ('A', 102, DATE'2026-12-20', 2000, 'completed'),
    ('A', 103, DATE'2026-12-30', 3000, 'completed'),
    ('B', 201, DATE'2026-12-01', 5000, 'completed'),
    ('C', 301, DATE'2026-10-01',  500, 'completed'),
    ('C', 302, DATE'2026-11-01',  700, 'completed'),
    ('D', 401, DATE'2026-12-31', 10000, 'canceled'),
    ('A', 103, DATE'2026-12-30', 3000, 'completed')
AS t(customer, order_id, purchased, amount, status);
```

## まず、注文数が正しくても困る例

```sql
SELECT
    customer,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS orders,
    SUM(amount) AS revenue
FROM lab4_orders
WHERE status = 'completed'
GROUP BY ROLLUP(customer)
ORDER BY customer NULLS LAST;
```

`ROLLUP` が作る総計行を含め、次の結果になりました。

![顧客 / 行数 / 注文 ID 数 / 売上](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/rfm-customer-segmentation/images/table-01.png)

A の行数と注文 ID 数に差があります。ここで `SUM(DISTINCT amount)` を使うと、別の注文でも金額が同じなら1回分しか加算されません。

## 合計する前に注文を1行にそろえる

```sql
CREATE OR REPLACE TEMP VIEW lab4_ok AS
SELECT DISTINCT customer, order_id, purchased, amount
FROM lab4_orders
WHERE status = 'completed'
    AND purchased <= DATE'2026-12-31';

SELECT COUNT(*) AS orders, SUM(amount) AS revenue FROM lab4_ok;
```

![集計対象 / 期待した合計 / 実測した合計](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/rfm-customer-segmentation/images/table-02.png)

今回は同じ内容の注文がそのまま2行あるので、完了分に絞ってから `SELECT DISTINCT` で取り除けます。この方法が使えるかは、各行が何を表しているかで決まります。

1注文に複数の明細がある場合は、明細 ID で重複を確認してから注文単位にまとめます。注文履歴に変更前後の行が入る場合は、先に最新の状態を確定します。完了後にキャンセルされた注文が古い完了行から戻るのを防ぐためです。

## 購入のない人は「0日前」にしない

```sql
SELECT customer, COUNT(*) AS row_count, COUNT(order_id) AS orders
FROM lab4_customers LEFT JOIN lab4_ok USING (customer)
GROUP BY customer
ORDER BY customer;
```

D と E は、どちらも `COUNT(*)` が1、`COUNT(order_id)` が0でした。LEFT JOIN で顧客の行は残り、対応する注文 ID は NULL になります。公式仕様どおり、式を指定した COUNT は NULL を数えません。

```sql
CREATE OR REPLACE TEMP VIEW lab4_scores AS
SELECT
    customer,
    datediff(DATE'2026-12-31', MAX(purchased)) AS r,
    COUNT(order_id) AS f,
    COALESCE(SUM(amount), 0) AS m
FROM lab4_customers LEFT JOIN lab4_ok USING (customer)
GROUP BY customer;
```

日付版の `datediff` は終了日、開始日の順です。最終購入日がない人は日数を NULL のまま残します。0日では基準日に購入した人と区別できません。金額は `COALESCE` で0にします。注文金額に欠損がないという前提です。

## どこから優良顧客と呼ぶか

今回は「7日以内、3回以上、5,000以上」をすべて満たす人を優良顧客と呼びます。60日以上購入がなければ休眠候補です。これらは説明用の仮定です。扱う商品や買い替えの周期に応じて決めてください。

```sql
SELECT
    customer, r, f, m,
    CASE
        WHEN f = 0 THEN '未購入'
        WHEN r <= 7 AND f >= 3 AND m >= 5000 THEN '優良顧客'
        WHEN r >= 60 THEN '休眠候補'
        ELSE '通常顧客'
    END AS segment
FROM lab4_scores
ORDER BY customer;
```

![顧客 / R（日） / F（回） / M（金額） / 実測した分類](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/rfm-customer-segmentation/images/table-03.png)

A の売上は9,000から6,000に戻りました。B は金額だけなら条件を満たしますが、頻度と経過日数の条件を満たしません。

CASE 式の入力を次の値に置き換えて、境界の前後でも判定を確認しました。再現するときは直前の SQL の `FROM lab4_scores` だけを次の句に置き換えます。

```sql
FROM VALUES
    ('P1',  7, 3, 5000),
    ('P2',  8, 3, 5000),
    ('P3',  7, 3, 4999),
    ('P4',  7, 2, 5000),
    ('P5', 59, 3, 5000),
    ('P6', 60, 3, 5000),
    ('P7', 60, 0,    0)
AS t(customer, r, f, m)
```

![日数・回数・金額 / 期待 / 実測](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/rfm-customer-segmentation/images/table-04.png)

最後の行は優先順位だけを試すための入力です。通常の集計では購入0回なら日数は NULL です。

## 相対的な位置を知りたいときは NTILE

```sql
SELECT
    customer,
    NTILE(3) OVER (ORDER BY r, customer) AS r_group,
    NTILE(3) OVER (ORDER BY f DESC, customer) AS f_group,
    NTILE(3) OVER (ORDER BY m DESC, customer) AS m_group
FROM lab4_scores
WHERE f > 0
ORDER BY customer;
```

購入者3人を各指標で3群に分け、良い側を1にしました。

![購入者 / R の群 / F の群 / M の群](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/rfm-customer-segmentation/images/table-05.png)

C のほうが頻繁に買っていても、購入金額では B が上です。

公式仕様では、NTILE は並べた行をグループに分けます。今回は同点でも割り当てを再現できるように顧客 ID を並び順に加えました。同じ指標値の顧客が別の群に分かれることもあります。対象者が変われば、自分の購入履歴が変わらなくても所属する群が変わり得ます。

施策の条件が「7日以内」なら CASE、購入者の中での位置を知りたいなら NTILE が使えます。今回は3人の比較で、実際の販促効果やリアルタイムの POS 連携は検証していません。

集計を見直すときは、注文数に加えて行数と売上を並べてみてください。今回のように6件という数字が合っていても、同じ注文を二度足しているかもしれません。

再現用の一時ビューは専用セッションを終了すると消えます。今回の検証では4つの一時ビューを明示的に削除し、残っていないことを確認しました。

## 参考資料

[Databricks Answers の購買行動分析](https://answers.databricks.com/ai-solution-recency-frequency-purchase-profiling)

[Databricks Community の POS 分析事例](https://community.databricks.com/t5/community-articles/solution-accelerator-series-real-time-point-of-sale-analytics/td-p/181265)

[datediff](https://docs.databricks.com/aws/en/sql/language-manual/functions/datediff)

[NTILE](https://docs.databricks.com/aws/en/sql/language-manual/functions/ntile)

[COUNT](https://docs.databricks.com/aws/en/sql/language-manual/functions/count)

[SUM](https://docs.databricks.com/aws/en/sql/language-manual/functions/sum)

#Databricks #SQL #RFM分析 #顧客分析 #データエンジニアリング
