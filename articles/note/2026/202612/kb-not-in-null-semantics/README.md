# Databricks SQL の NOT IN で検索結果が突然0件になる理由

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL の除外条件に NULL が混ざったとき、どの顧客行が残るかを検証します。

[NULL の扱い](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-null-semantics) ・ [JOIN の構文](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-join)

## この記事の全体像

顧客6行から ID が2と4の行を除くとき、除外リストに NULL が1行あるだけで、`WHERE ... NOT IN` の結果は0行になりました。顧客側の ID 不明行を残すなら `NOT EXISTS` と `=` で3行、NULL 同士も同じキーとして扱うなら `<=>` で2行です。

![顧客 6行から 2、4、NULL を除外。NOT IN → 0行　真になる行がない。NOT EXISTS と = → 3行　対象側の NULL も残る。NOT EXISTS と <=> → 2行　NULL 同士も一致](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9d2a3d943423103d3c118b37b10c610ad991164b/articles/note/2026/202612/kb-not-in-null-semantics/images/01-overview.png)

除外対象にNULLを1件足したときの6行を追い、対象側のNULLを残す条件も区別します。

|除外リストは2、4、NULL|残った row_id|残った行数|
|---|---|---|
|A　NOT IN|なし|0|
|B　右の NULL を取り除いて NOT IN|1、3|2|
|C　NOT EXISTS と =|1、3、5|3|
|D　LEFT ANTI JOIN と =|1、3、5|3|
|E　LEFT JOIN と =、未一致を抽出|1、3、5|3|
|F　NOT EXISTS と <=>|1、3|2|
|G　LEFT ANTI JOIN と <=>|1、3|2|

方式ごとの期待値と実測は、行番号と顧客 ID の両方で一致しました。A では ID が1と3の行まで消えます。B〜G の間で違いが出るのは、顧客 ID が NULL の5行目だけです。

## なぜ顧客 ID が1の行まで消えるのか

[Databricks の Knowledge Base](https://kb.databricks.com/en_US/dbsql/sql-filters-using-not-in-returning-zero-rows-instead-of-expected-number-of-rows) は、除外対象に NULL があるときの0件の事例を説明しています。2025年10月3日は記事の最終公開日です。ここでは、除外リストと顧客の両方に NULL を入れて確かめます。

公式の三値論理に沿って、`1 NOT IN (2, 4, NULL)` を考えます。1は2とも4とも異なりますが、NULL と異なるかどうかは不明です。すべての値と異なるとは確定できず、判定は UNKNOWN です。一方、2はリストに一致するので判定は FALSE です。WHERE が通すのは TRUE の行だけです。

## 6行の顧客データで再現する

2026年12月31日（日本時間）に AWS の既存 Serverless SQL Warehouse（Databricks SQL 2026.49）で実行しました。Warehouse を利用できる権限が必要です。SQL は VALUES と共通テーブル式だけで完結します。テーブル作成や管理設定の変更はありません。

公式資料の対象は Databricks SQL と Databricks Runtime です。ほかのクラウドや Edition、個別の Runtime 版での同一性は確認していません。

主な結果は Warehouse で取得しました。比較用の Serverless Jobs（Spark 4.2.0）でも、専用カタログの作成・削除を含む検証用 Notebook を実行し、行集合と判定列の値が一致しました。

顧客 ID の2は2回登場します。行の重複を隠さないよう、結果には元の行を表す row_id も残します。右側の hit は実在する行なら必ず1です。

```sql
WITH c(row_id, customer_id) AS (
    VALUES (1,1),(2,2),(3,3),(4,4),(5,NULL),(6,2)
), x(customer_id, hit) AS (
    VALUES (2,1),(4,1),(NULL,1)
)
SELECT c.row_id, c.customer_id
FROM c
WHERE c.customer_id NOT IN (SELECT customer_id FROM x)
ORDER BY c.row_id;
```

A の結果は空です。上の SQL の WHERE 行を、次のいずれか1つに置き換えます。D、E、G は FROM c に続けて JOIN を書きます。

```sql
-- B
WHERE c.customer_id NOT IN (
    SELECT customer_id FROM x WHERE customer_id IS NOT NULL
)

-- C
WHERE NOT EXISTS (
    SELECT 1 FROM x WHERE x.customer_id = c.customer_id
)

-- D
LEFT ANTI JOIN x ON c.customer_id = x.customer_id

-- E
LEFT JOIN x ON c.customer_id = x.customer_id
WHERE x.hit IS NULL

-- F
WHERE NOT EXISTS (
    SELECT 1 FROM x WHERE x.customer_id <=> c.customer_id
)

-- G
LEFT ANTI JOIN x ON c.customer_id <=> x.customer_id
```

C と D は、右に等号で一致する行が1件もなければ左の行を返します。NULL 同士を等号で比べても TRUE にはならないため、5行目が残ります。F と G の NULL 安全等価演算子は NULL 同士を一致と判定するため、この例では5行目が消えます。

## 除外リストが空になったらどうなるか

表の数字は残った row_id です。すべての組み合わせで、行ごとの期待値と実測が一致しました。

|変えた条件|A|B|C・D・E|F・G|
|---|---|---|---|---|
|右が空|全6行|全6行|全6行|全6行|
|右が NULL だけ|なし|全6行|全6行|1、2、3、4、6|
|右に2をもう1行追加|なし|1、3|1、3、5|1、3|
|左から NULL を除外|なし|1、3|1、3|1、3|

空の右側は x の中を `SELECT CAST(NULL AS INT), 1 WHERE FALSE` に、NULL だけなら `VALUES (CAST(NULL AS INT),1)` に置き換えます。右の重複は `(2,1)` を追加し、左の NULL 除外は c から `(5,NULL)` を外して、それぞれ初期状態から試します。実測では左の NULL を同じ条件のフィルターで除き、境界条件ごとに7方式を UNION ALL でまとめて照合しました。初期データでは記事の SQL も1方式ずつ実行しました。

B では右が NULL だけだと、NULL 除去後に空のリストになります。そのため左の NULL も通りました。ID 不明行を必ず除く要件には、左にも `c.customer_id IS NOT NULL` を明記します。左だけに書いても、右に NULL が残った A は0行のままです。

## WHERE の前に判定値を表示するときの注意

最初の SQL の WITH 部分を残し、SELECT 以降を次に替えます。

```sql
SELECT row_id, customer_id,
    customer_id NOT IN (SELECT customer_id FROM x) AS subquery_result,
    customer_id NOT IN (2,4,CAST(NULL AS INT)) AS list_result,
    customer_id NOT IN (
        SELECT customer_id FROM x WHERE customer_id IS NOT NULL
    ) AS clean_result
FROM c ORDER BY row_id;
```

|row_id|三値論理の期待（右に NULL あり）|サブクエリ実測|値リスト実測|右の NULL を除去したサブクエリ実測|
|---|---|---|---|---|
|1、3|NULL|FALSE|NULL|TRUE|
|2、4、6|FALSE|FALSE|FALSE|FALSE|
|5|NULL|FALSE|NULL|FALSE|

値リスト版は期待どおりでした。一方、サブクエリ版は6行とも FALSE で、右の NULL を除去しても5行目は期待した NULL と異なり FALSE でした。サブクエリ版の判定だけを row_id とともに表示しても全行 FALSE で、判定式を括弧で囲み `IS NULL` を付けた結果も全行 FALSE です。

今回の WHERE の行集合は三値論理による予想に一致しますが、表示値まで同じとは限りません。原因や他のバージョンでの挙動は未確認です。単一の INT キーで不明と不一致を監査するには、次のように条件を分けます。初期データでは1、3、5が NULL、2、4、6が FALSE になりました。

```sql
SELECT row_id,
    CASE
        WHEN NOT EXISTS (SELECT 1 FROM x) THEN TRUE
        WHEN EXISTS (SELECT 1 FROM x WHERE x.customer_id = c.customer_id) THEN FALSE
        WHEN c.customer_id IS NULL OR EXISTS (
            SELECT 1 FROM x WHERE x.customer_id IS NULL
        ) THEN NULL
        ELSE TRUE
    END AS logical_result
FROM c ORDER BY row_id;
```

この CASE 式に対して右を空にすると、6行とも TRUE でした。右が2と4だけの場合は、1、3行目が TRUE、2、4、6行目が FALSE、5行目が NULL です。空のときの条件を先に置くと、左が NULL でも比較対象がない場合を区別できます。

## LEFT JOIN で一致した行を未一致と誤認する例

E の結合条件を `<=>` に替えたとき、未一致の判定に `WHERE x.customer_id IS NULL` を使うと1、3、5が残りました。5行目は右の NULL と一致しているのに、右キーの値も NULL なので条件を通ります。`WHERE x.hit IS NULL` なら、一致した行は必ず1を持つため、残るのは1、3だけです。

## 実行計画で確認できた範囲

A、D、G の WITH の直前に `EXPLAIN FORMATTED` を加えて比較しました。3つとも初期物理計画に `PhotonBroadcastHashJoin LeftAnti` があり、A と D の結合キーは1つでした。G では `coalesce(customer_id, 0)` と `isnull(customer_id)` の2つが並びました。NULL と実際の0を区別できます。

A の `EXPLAIN EXTENDED` には、左右の ID が等しいか、等号の結果が NULL かを調べる `OR isnull(...)` が現れました。これは KB が説明する NULL を考慮した反結合に対応します。この計画は WHERE のもので、SELECT 列の差の原因までは特定できません。この小さい入力から性能差も判断できません。

## まとめ

ID が不明な顧客も残すなら、通常の等号で NOT EXISTS または LEFT ANTI JOIN を使います。NULL 同士を同じキーとみなすなら `<=>` を選びます。

ID 不明行を常に除くなら、左に `c.customer_id IS NOT NULL` を加えます。NOT IN を使う場合は、右の NULL も除いてください。

## 参考資料

- [Knowledge Base の NOT IN 事例](https://kb.databricks.com/en_US/dbsql/sql-filters-using-not-in-returning-zero-rows-instead-of-expected-number-of-rows)
- [NULL semantics](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-null-semantics)
- [JOIN](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-join)
- [EXPLAIN](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-explain)

#Databricks #SQL #NULL #データ品質 #データエンジニアリング
