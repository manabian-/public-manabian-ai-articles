# Databricks の単価改定で料金が二重に？ 7月1日0時を SQL で正しく結合する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks で実行した結果をもとに執筆しました。Claude Code による技術査読は未完了です。

7月1日0時に単価が0.40から0.50に変わります。ちょうど0時から20単位を使いました。新しい単価を掛けると10.00です。ところが、利用時刻が価格の有効期間に入っているかを `BETWEEN` で調べたら、金額は18.00になりました。

差額の8.00は、同じ20単位に旧単価を掛けた分です。今回は、**開始時刻を含め、終了時刻を含めない**条件で旧単価との重複を解消できました。さらに、金額の合計だけでは気づけない単価不明の利用が1件ありました。

## 料金表に履歴がある理由

Databricks の公式資料によると、`system.billing.list_prices` には SKU の価格が変更されるたびにレコードが追加されます。利用履歴の `system.billing.usage` に対して、同じ SKU の価格が複数見つかることがあります。

Databricks Community で、直接共有したストリーミングテーブルの処理費用を誰が負担するかという質問を見かけました。今回は費用を調べる際の前提として、利用時点の単価をどう選ぶかに絞って検証しました。共有時の費用負担はこの実験では分かりません。

## 架空の単価3行と利用5行を作る

2026年12月29日、AWS の Databricks Serverless Notebook Job で Spark SQL を実行しました。Spark は 4.2.0、Runtime 表示は `19.19.x-aarch64-photon-scala2.13` です。

実際の課金テーブルは読んでいません。今回の一時ビューの実験に課金データの閲覧権限は不要です。実システムテーブルを直接読む際は、USE CATALOG、USE SCHEMA、SELECT の権限を確認してください。

金額はすべて架空の米ドル建てで、利用単位とアカウントは共通です。時刻は UTC の値をタイムゾーン情報のない `TIMESTAMP_NTZ` にそろえました。この型が自動的に UTC に変換するわけではありません。

次の SQL は同名のビューがない新しいセッションで順に実行してください。

```sql
CREATE OR REPLACE TEMP VIEW demo_prices_05 AS
SELECT sku, 'AWS' AS cloud, 'USD' AS currency,
       CAST(s AS TIMESTAMP_NTZ) AS valid_from,
       CAST(e AS TIMESTAMP_NTZ) AS valid_to,
       CAST(p AS DECIMAL(8, 2)) AS price
FROM VALUES
    ('A', '2026-01-01 00:00:00', '2026-07-01 00:00:00', 0.40),
    ('A', '2026-07-01 00:00:00', NULL, 0.50),
    ('B', '2026-01-01 00:00:00', NULL, 0.20)
AS t(sku, s, e, p);

CREATE OR REPLACE TEMP VIEW demo_usage_05 AS
SELECT id, sku, 'AWS' AS cloud,
       CAST(s AS TIMESTAMP_NTZ) AS ts,
       CAST(s AS TIMESTAMP_NTZ) + INTERVAL 1 HOUR AS te,
       CAST(q AS DECIMAL(12, 2)) AS qty
FROM VALUES
    (1, 'A', '2026-06-30 23:00:00', 10),
    (2, 'A', '2026-07-01 00:00:00', 20),
    (3, 'A', '2026-07-02 10:00:00', 5),
    (4, 'B', '2026-07-02 10:00:00', 30),
    (5, 'C', '2026-07-02 10:00:00', 10)
AS t(id, sku, s, q);
```

各利用は1時間です。ID 1 は改定ちょうどに終了し、ID 2 はその瞬間に始まります。SKU C は単価表に登録していません。

## 価格が何件一致したかを表示する

```sql
SELECT u.id, u.sku, p.price, u.qty * p.price AS amount,
       COUNT(*) OVER () AS n_rows,
       COUNT(p.price) OVER (PARTITION BY u.id) AS matches,
       SUM(u.qty * p.price) OVER () AS known_amount
FROM demo_usage_05 u
LEFT JOIN demo_prices_05 p
    ON u.sku = p.sku
    AND u.cloud = p.cloud
    AND p.currency = 'USD'
    AND u.ts >= p.valid_from
    AND (p.valid_to IS NULL OR u.ts < p.valid_to)
ORDER BY u.id, p.price;
```

`valid_to` が NULL のときは終了時刻の制限を設けません。価格の照合条件を LEFT JOIN の ON にまとめると、単価のない利用も調べられます。

![ID / SKU / 一致数 / 単価 / 金額](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/billing-temporal-join/images/table-01.png)

実測では5行すべてが残り、**単価が分かる4件の小計は22.50** です。SUM は NULL を集計しません。ID 5 の料金を0とみなすと、単価表の登録漏れが見えなくなります。

`known_amount` はウィンドウ関数で求めた合計で、各行に同じ値が表示されます。この列をさらに合計すると過大集計になります。

この例では利用 ID は一意で、単価表の価格は必ず数値です。そのため、`COUNT(p.price)` で価格の一致数を確認できます。実務で価格も NULL になり得る場合は、一致した単価行で必ず値が入る列を数え、価格の欠損は別途調べます。

## 4通りの結合でいくら変わるか

上の SQL の LEFT JOIN から ORDER BY の手前までを、次の各ブロックで置き換えます。

最初は SKU だけで結合します。

```sql
INNER JOIN demo_prices_05 p ON u.sku = p.sku
```

A の35単位すべてに両方の単価が掛かり、B の6.00を足すと37.50です。内部結合のため C は消えます。

次は終了時刻が未定の単価だけを使います。

```sql
INNER JOIN demo_prices_05 p ON u.sku = p.sku AND p.valid_to IS NULL
```

このサンプルでは各 SKU の最新単価だけが残ります。ID 1 の金額まで5.00になり、1.00多くなりました。将来の改定を事前に登録できる表では、終了未定という条件だけで現在有効な価格を選ぶこともできません。

最後は両端を含む BETWEEN を使います。

```sql
LEFT JOIN demo_prices_05 p
    ON u.sku = p.sku
    AND u.cloud = p.cloud
    AND p.currency = 'USD'
    AND u.ts BETWEEN p.valid_from AND COALESCE(p.valid_to, u.ts)
```

終了が未定なら上限に照合中の利用開始時刻を入れ、上限の判定を通しています。旧価格の終了と新価格の開始が同じ時刻なので、ID 2 には8.00と10.00の2行が返りました。

![条件 / 期待行数 / 実測行数 / 期待金額 / 実測金額](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/billing-temporal-join/images/table-02.png)

金額は各条件で単価と結び付いた行の合計です。内部結合の2例では、単価不明の件数は結合後の結果だけからは分かりません。

## 期間を半開区間にしても防げないこと

価格表や利用履歴を一部変え、追加で確かめました。

![変更した条件 / 期待 / 実測](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/de51f75099629efd7ea0efddebeaf6bfa58bd6b5/articles/note/2026/202612/billing-temporal-join/images/table-03.png)

旧価格を23時に終了させたとき、最初は空白を調べるつもりで0時を指定しました。結果は1件でした。0時にはもう新価格が有効です。空白の内側にある23時30分でも試し、0件になることを確認しました。

クラウドと通貨を区別した例では、価格表の AWS・米ドルだけを対象にしました。実際にはアカウントや利用単位も確認します。通貨をそろえる場合は、価格表で対象通貨を選ぶ処理と為替換算を区別してください。

マイナスの利用は符号を残し、10.00から1.00を差し引きました。実際の訂正には、元の記録を打ち消す RETRACTION や訂正後の内容を示す RESTATEMENT があります。今回の簡略例は、その一連の処理を再現していません。

## 改定時刻をまたぐ場合はどうするか

ID 1 の利用を30分後ろへずらし、23時30分から翌0時30分までの10単位にしました。

```sql
WITH span AS (
    SELECT sku, ts + INTERVAL 30 MINUTES AS s, te + INTERVAL 30 MINUTES AS e, qty
    FROM demo_usage_05 WHERE id = 1
),
pieces AS (
    SELECT u.*, p.price, p.valid_from,
           TIMESTAMPDIFF(SECOND, GREATEST(u.s, p.valid_from),
               LEAST(u.e, COALESCE(p.valid_to, u.e))) AS seconds_used
    FROM span u
    JOIN demo_prices_05 p ON u.sku = p.sku
        AND u.e > p.valid_from AND (p.valid_to IS NULL OR u.s < p.valid_to)
)
SELECT price, seconds_used,
       SUM(CASE WHEN s >= valid_from THEN qty * price END) OVER () AS at_start,
       SUM(qty * price * CAST(seconds_used AS DECIMAL(8, 0))
           / CAST(TIMESTAMPDIFF(SECOND, s, e) AS DECIMAL(8, 0))) OVER () AS prorated
FROM pieces ORDER BY valid_from;
```

開始時刻の価格だけを使うと4.00です。1時間にわたり利用量が均等に発生したと仮定すると、改定の前後に1,800秒ずつ、各5単位を割り当てます。5 × 0.40 と 5 × 0.50 の合計は4.50で、SQL の実測も一致しました。

この例の価格表は重複も空白もなく、対象クラウド・通貨は一つです。時間比例が妥当かどうかは、利用量の発生の仕方と課金ルールに依存します。実際の請求にこの配分が使われるかは検証していません。

## 料金を集計する前に

私なら利用 ID ごとの一致数を最初に確認します。1件ならその価格を使えます。0件なら価格の欠落や結合条件を、2件以上なら有効期間の重複やクラウド・通貨の混在を調べます。これは1回の利用に一つの価格を対応させる場合の確認手順です。

公表価格による推計では、通常の価格か、プロモーションを加味した `pricing.effective_list` かも明示します。契約割引を反映した実際の請求額や、クラウド側で別途発生するインフラ費用は、今回の掛け算だけでは求められません。

## 参考資料

[Community の共有テーブルに関する質問](https://community.databricks.com/t5/administration-architecture/who-pays-for-a-directly-shared-streaming-table-using-classic/td-p/181982)

[Pricing system table reference](https://docs.databricks.com/aws/en/admin/system-tables/pricing)

[Billable usage system table reference](https://docs.databricks.com/aws/en/admin/system-tables/billing)

[System tables reference](https://docs.databricks.com/aws/en/admin/system-tables/)

[between predicate](https://docs.databricks.com/aws/en/sql/language-manual/functions/between)

#Databricks #SQL #FinOps #データエンジニアリング #コスト管理
