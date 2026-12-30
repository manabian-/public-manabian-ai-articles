# 移行順は最短経路で決めていい？ Databricks SQL の再帰 CTE で依存関係をたどる

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。実機での SQL 実行と出力の照合も生成AIが担当しました。

## この記事の全体像

整形済みの注文（silver_orders）からダッシュボードへ近道を1本足すと、元の注文（raw_orders）からは最短2段、最長3段になりました。全起点から最短の段数で移行順を決めると、7つの依存関係のうち1つで依存元と依存先が同じ段階に並びました。最長の段数を使うと、7つすべてで依存元が先になりました。

![依存元からの最大深度で分けると、raw が段階0、silver が1、gold が2、dashboard_sales が3です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/recursive-cte-dependencies/images/01-overview.png)

依存元からの最大深度で分けると、raw が段階0、silver が1、gold が2、dashboard_sales が3です。

## 近道が増えても、準備が早く終わるとは限らない

たとえば、売上ダッシュボードに注文の明細と集計済みの売上を両方表示します。注文の明細が読めるようになった時点で、ダッシュボードを移行してもよいでしょうか。集計済みの売上がまだ届いていないなら、片方の表示しか準備できません。

この疑問のきっかけは、2026年12月29日（UTC）の Databricks Blog で紹介された Genie Migrate Assessment の移行計画です。今回は人が用意した依存関係の表を使い、SQL でどこまで判断できるかを試しました。Genie Migrate の操作や Unity Catalog の業務リネージの取得は行っていません。

## 依存関係を6行で用意する

公式の CTE リファレンスでは、再帰 CTE と MAX RECURSION LEVEL の対象は Databricks SQL と Databricks Runtime 17.0 以降です。2026年12月30日（日本時間）に AWS 版 Databricks の Serverless Notebook Job で spark.sql を実行し、current_version() の DBR 表記は 19.19.x、Spark は 4.2.0 でした。全起点で最短と最長を比較する追加試験には Serverless SQL Warehouse を使いました。17.0 そのものでは試していません。

実行には検証用の Notebook を動かせる環境が必要です。下の SQL は同じセッションで順に実行してください。現在のスキーマやセッションに同名の永続ビューや一時ビューがないことを事前に確かめ、名前が重なる場合は例中の cte30_edges をすべて別名に変えてください。

```sql
CREATE TEMP VIEW cte30_edges AS
SELECT * FROM VALUES
    ('raw_orders', 'silver_orders'),
    ('raw_customers', 'silver_customers'),
    ('silver_orders', 'gold_sales'),
    ('silver_customers', 'gold_sales'),
    ('gold_sales', 'dashboard_sales'),
    ('silver_orders', 'gold_inventory')
AS t(upstream, downstream);
```

左が依存元、右が依存先です。売上集計の gold_sales には、注文と顧客の両方が必要です。ここでは1行が1つの必須依存を表し、重複した辺はありません。名前だけが登場する dashboard_sales も1つの処理対象として数えます。

## 注文の変更はどこまで届くか

```sql
WITH RECURSIVE walk(node, depth) MAX RECURSION LEVEL 8 AS (
    SELECT 'raw_orders', 0
    UNION ALL
    SELECT e.downstream, w.depth + 1
    FROM walk w
    JOIN cte30_edges e ON e.upstream = w.node
)
SELECT node, depth
FROM walk
WHERE depth > 0
ORDER BY depth, node;
```

初期行は raw_orders の深さ0です。UNION ALL の下では、直前の段階のノードから出る辺をたどり、深さを1ずつ増やします。最後に深さ0を除けば、起点自身は件数に入りません。

![深さ / 実際に到達した下流。1 / silver_orders。2 / gold_inventory、gold_sales。3 / dashboard_sales](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/recursive-cte-dependencies/images/02-table.png)

影響先は4件です。注文を変更しても、同じ売上集計が参照する顧客の処理には、この向きでは到達しません。

逆に「ダッシュボードを動かすには何が必要か」を調べるときは、起点と辺をたどる向きを変えます。

```sql
WITH RECURSIVE walk(node, depth) MAX RECURSION LEVEL 8 AS (
    SELECT 'dashboard_sales', 0
    UNION ALL
    SELECT e.upstream, w.depth + 1
    FROM walk w
    JOIN cte30_edges e ON e.downstream = w.node
)
SELECT node, depth
FROM walk
WHERE depth > 0
ORDER BY depth, node;
```

実測では深さ1に gold_sales、深さ2に silver_customers と silver_orders、深さ3に raw_customers と raw_orders が並び、合計5件でした。注文から枝分かれする gold_inventory はダッシュボードの依存元には含まれません。

## 起点を一つに絞らず、移行段階を決める

全体の順序を決めるには、入ってくる辺のないノードすべてを深さ0に置きます。EXCEPT で「依存元に登場し、依存先には登場しない名前」を残します。

```sql
WITH RECURSIVE roots AS (
    SELECT upstream AS node FROM cte30_edges
    EXCEPT
    SELECT downstream FROM cte30_edges
),
walk(node, depth) MAX RECURSION LEVEL 8 AS (
    SELECT node, 0 FROM roots
    UNION ALL
    SELECT e.downstream, w.depth + 1
    FROM walk w
    JOIN cte30_edges e ON e.upstream = w.node
),
plan AS (
    SELECT node, MAX(depth) AS stage
    FROM walk
    GROUP BY node
)
SELECT * FROM plan ORDER BY stage, node;
```

![段階 / 実測した処理対象。0 / raw_customers、raw_orders。1 / silver_customers、silver_orders。2 / gold_inventory、gold_sales。3 / dashboard_sales](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/recursive-cte-dependencies/images/03-table.png)

MAX を選ぶ理由は、あるノードに到達する最長の経路に、そこから出る辺を1本足せば、依存先に届く経路になるからです。有限で循環のないグラフなら、依存先の最大深度は依存元の最大深度より少なくとも1大きくなります。ここで測るのは依存の段数です。個々の処理時間や並列実行できる台数は計算に入れていません。

念のため、直前の SQL の最後の SELECT だけを次に差し替えて、元の辺を全件点検しました。

```sql
SELECT e.*, u.stage AS src_stage, d.stage AS dst_stage,
    u.stage < d.stage AS ordered
FROM cte30_edges e
LEFT JOIN plan u ON e.upstream = u.node
LEFT JOIN plan d ON e.downstream = d.node
ORDER BY e.upstream, e.downstream;
```

全6行の ordered が true でした。ただし、元の6辺では最短と最長が同じなので、この結果だけではどちらを使うべきか決まりません。LEFT JOIN にすると、段階が割り当てられていない端点も残ります。実務では ordered が false の辺に加え、NULL になった辺も調査対象にします。

## 近道を1本足すと、何件に増えるか

元の一時ビューを変えずに、ダッシュボードが整形済みの注文明細を直接参照する経路を追加します。依存の向きは silver_orders から dashboard_sales です。

```sql
WITH RECURSIVE edges AS (
    SELECT * FROM cte30_edges
    UNION ALL
    SELECT 'silver_orders', 'dashboard_sales'
),
walk(node, depth) MAX RECURSION LEVEL 8 AS (
    SELECT 'raw_orders', 0
    UNION ALL
    SELECT e.downstream, w.depth + 1
    FROM walk w
    JOIN edges e ON e.upstream = w.node
)
SELECT node, COUNT(*) AS paths,
    MIN(depth) AS shortest, MAX(depth) AS longest
FROM walk
WHERE depth > 0
GROUP BY node
ORDER BY node;
```

dashboard_sales に届く2経路を並べると、最短と最長の差が見えます。

```text
raw_orders → silver_orders
           → dashboard_sales

raw_orders → silver_orders
           → gold_sales → dashboard_sales
```

実測では GROUP BY 後の行数は4、paths の合計は5でした。dashboard_sales の行だけが2経路で、最短2、最長3です。最短を移行段階にすると、依存元の gold_sales と同じ段階2に並んでしまいます。

## 最短と最長で全7辺を点検する

ここまでは raw_orders から近道をたどった結果です。顧客側からも経路が来るので、追加実験ではすべての起点から段階を決め直し、両方の方法で各辺を点検しました。下は単独で実行できる SQL です。

```sql
WITH RECURSIVE edges AS (
    SELECT * FROM VALUES
        ('raw_orders', 'silver_orders'),
        ('raw_customers', 'silver_customers'),
        ('silver_orders', 'gold_sales'),
        ('silver_customers', 'gold_sales'),
        ('gold_sales', 'dashboard_sales'),
        ('silver_orders', 'gold_inventory'),
        ('silver_orders', 'dashboard_sales')
    AS t(upstream, downstream)
),
roots AS (
    SELECT upstream AS node FROM edges
    EXCEPT
    SELECT downstream FROM edges
),
walk(node, depth) MAX RECURSION LEVEL 8 AS (
    SELECT node, 0 FROM roots
    UNION ALL
    SELECT e.downstream, w.depth + 1
    FROM walk w
    JOIN edges e ON e.upstream = w.node
),
plan AS (
    SELECT node, MIN(depth) AS lo, MAX(depth) AS hi
    FROM walk
    GROUP BY node
)
SELECT e.*,
    u.lo AS src_min, d.lo AS dst_min, u.lo < d.lo AS min_ok,
    u.hi AS src_max, d.hi AS dst_max, u.hi < d.hi AS max_ok
FROM edges e
LEFT JOIN plan u ON e.upstream = u.node
LEFT JOIN plan d ON e.downstream = d.node
ORDER BY e.upstream, e.downstream;
```

最後の入力行を外して直前のカンマを削ると、元の6辺でも同じ比較ができます。実際に両方を実行し、上流の段階が下流より小さかった辺を数えました。

![入力 / 最短で決定 / 最長で決定。元の6辺 / 6件中6件 / 6件中6件。近道を含む7辺 / 7件中6件 / 7件中7件](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/recursive-cte-dependencies/images/04-table.png)

差がついたのは gold_sales → dashboard_sales です。最短で決めると段階2から2、最長なら段階2から3でした。近道で注文明細が手に入っても、売上集計を待つ必要は残ります。

## 途中で同じテーブルに戻ったら

今度は近道を外し、元の6辺に dashboard_sales から silver_orders へ戻る辺だけを加えます。

```sql
WITH RECURSIVE edges AS (
    SELECT * FROM cte30_edges
    UNION ALL
    SELECT 'dashboard_sales', 'silver_orders'
),
walk(node, path, is_cycle) MAX RECURSION LEVEL 8 AS (
    SELECT 'raw_orders', array('raw_orders'), false
    UNION ALL
    SELECT e.downstream,
        concat(w.path, array(e.downstream)),
        array_contains(w.path, e.downstream)
    FROM walk w
    JOIN edges e ON e.upstream = w.node
    WHERE NOT w.is_cycle
)
SELECT node, size(path) - 1 AS depth, path, is_cycle
FROM walk
ORDER BY depth, node;
```

深さ4で silver_orders に戻った1行だけが true になりました。起点と再訪行を含む出力は6行で、深さ5には進みませんでした。array_contains は現在の経路上に次のノードがあるかを調べます。別の経路で同じノードに到達しても、それだけで循環にはなりません。

再訪した行は記録に残し、次のステップで展開を止めています。循環が見つかった場合は移行段階の確定を保留し、相互依存をどう解消するかを先に決めます。

今回の検出範囲は raw_orders から届く部分だけです。起点のない循環成分や、辺の一覧に登場しない独立したテーブルは見逃します。運用では対象台帳と段階表を突き合わせ、未割り当てがあればその部分も別途探索してください。

## 上限に達したら、循環なのか

公式仕様では再帰ステップの既定上限は100です。今回は小さな入力に合わせて8としました。最初の下流探索だけで MAX RECURSION LEVEL 8 を MAX RECURSION LEVEL 1 に置き換えると、循環のない6辺でも次のエラーになりました。

```text
RECURSION_LEVEL_LIMIT_EXCEEDED
```

上限エラーは正常な経路が長い場合にも起きます。実運用では、深さに加えて分岐の多さにも注意してください。UNION ALL で経路を残すと、到達先の数が少なくても途中の行数が増えます。公式仕様には深さとは別に、結果行数の上限も原則100万行とあります。今回はその境界までは試していません。

## 期待値と実測の照合

![確認項目 / 期待値 / 実測値。下流の一意な到達先 / 4件 / 4件。上流の一意な依存元 / 5件 / 5件。全体の段階 / 0〜3 / 0〜3。依存元が先の辺 / 6件 / 6件。近道追加後の到達先と経路 / 4件・5経路 / 4件・5経路。表示先の最短・最長 / 2・3 / 2・3。近道ありで依存元が先の辺（最短・最長） / 6件・7件 / 6件・7件。戻り辺追加後の再訪 / 深さ4で1件 / 深さ4で1件。再帰上限1 / 上限エラー / 上限エラー](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/recursive-cte-dependencies/images/05-table.png)

Notebook では作成した一時ビューだけを最後に削除しました。削除文は作成が成功した同じセッションでだけ実行してください。セッションが切れたら削除文だけを再実行しないでください。SHOW VIEWS の結果は0件でした。

```sql
DROP VIEW IF EXISTS cte30_edges;
SHOW VIEWS LIKE 'cte30_edges';
```

## 参考資料

[着想となった Databricks Blog の移行計画](https://www.databricks.com/blog/confidently-plan-your-migration-databricks-lakehouse-genie-migrate-assessment-now-generally)

[Databricks SQL の共通テーブル式と再帰の公式仕様](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-cte)

#Databricks #SQL #再帰CTE #データ移行 #データエンジニアリング
