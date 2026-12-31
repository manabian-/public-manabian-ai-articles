# Databricks SQL の ANSI モードで発生するエラーと安全なデータ変換方法

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks SQL の ANSI モードで文字列を整数に変換し、除算と加算の失敗をどこまで区別できるか検証します。

[ANSI_MODE](https://docs.databricks.com/aws/en/sql/language-manual/parameters/ansi_mode) ・ [try_cast](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_cast) ・ [try_divide](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_divide) ・ [try_add](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_add)

## この記事の全体像

変換に失敗した金額と、もともと欠損していた金額をすべて0にすると、平均はどう変わるでしょうか。合成データ6件では、変換できた3件だけの平均は83.33、NULLを0で補った全6件の平均は41.67でした。集計の分母を選べるように、元の値と失敗理由を残します。

![金額の文字列 6件  →  TRY_CAST で整数へ。有効な値 → 100、200、−50 の3件。NULL の内訳 → 元の欠損 1件 ＋ 変換失敗 2件。平均の分母 → 有効値は 250 ÷ 3、ゼロ補完は 250 ÷ 6](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9d2a3d943423103d3c118b37b10c610ad991164b/articles/note/2026/202612/kb-ansi-safe-conversion/images/01-overview.png)

6件の文字列を変換して、欠損と変換失敗を分けた場合とゼロで補った場合の平均を比較します。

| 入力 | 通常の演算 | TRY系関数の結果 | 判断材料 |
|---|---|---|---|
| 文字列 ABC | INT変換エラー | NULL | 形式を確認 |
| 文字列 2147483648 | INT変換エラー | NULL | 整数の範囲を確認 |
| 金額200、数量0 | ゼロ除算エラー | NULL | 金額は有効 |
| INT最大値に1を加算 | 桁あふれ | NULL | 加算前の型を確認 |

同じNULLが返っても、どの指標から除くかは異なります。

## ANSIを有効にしたまま集計するには

Databricksの[KBの移行ガイド](https://kb.databricks.com/dbsql/databricks-sql-ansi-enablement-guide)は、ANSIを有効にすると既存の処理でどのようなエラーが起きるかを解説しています。2025年7月14日は記事の最終公開日です。

公式仕様では、ANSI_MODE が TRUE のとき、不正な文字列のINT変換や整数の桁あふれでエラーが起きます。FALSE にすると演算によっては桁あふれした値が返るため、処理が完了しても金額の誤りを見落とす危険があります。

今回のような文字列からINTへの変換では、`TRY_CAST` が形式不正や範囲超過でNULLを返します。そもそも変換できない型の組み合わせでは、`TRY_CAST` でもエラーになります。`TRY_DIVIDE` は分母が0なら、`TRY_ADD` は今回のINT加算があふれればNULLを返します。3関数の公式資料はDatabricks SQLとDatabricks Runtime 10.4 LTS以降を対象としています。

## 環境と設定の確認

2026年12月31日（日本時間）、生成AIがAWS版Databricksの既存Serverless SQL WarehouseにStatement Execution APIからSQLを1文ずつ送信しました。`SELECT current_version().dbsql_version` は `2026.49`、`SET ANSI_MODE` は `true` でした。[Warehouseでクエリを実行する権限](https://docs.databricks.com/aws/en/compute/sql-warehouse/create)（CAN USEなど）が必要です。以下のSQLは合成データだけで完結し、テーブルを作りません。

SQL Warehouseではセッション単位で `SET ANSI_MODE = TRUE` と指定できます。今回はWarehouseの設定を変更していません。APIの別リクエストにセッション設定が引き継がれるかは未検証です。公式資料では2022年10月19日以降に作成したアカウントのシステム既定値はTRUEですが、実行先で確認してください。

Sparkを使うNotebookでは、対応する設定を `spark.conf.get("spark.sql.ansi.enabled")` で確認し、セッション単位で `spark.conf.set("spark.sql.ansi.enabled", "true")` と指定します。以下の実測表はWarehouseの出力です。

## エラーを1文ずつ再現する

次のSQLは個別に実行します。6行をまとめたCASTが失敗した場合、最初の例外だけではすべての原因を把握できません。そこで不正文字列と上限超過も別々に試しました。

```sql
SELECT CAST(raw_amount AS INT)
FROM VALUES (1,'100'),(2,'200'),(3,'ABC'),
            (4,NULL),(5,'2147483648'),(6,'-50') AS src(id,raw_amount)
ORDER BY id;

SELECT CAST('ABC' AS INT);
SELECT CAST('2147483648' AS INT);
SELECT 200 / 0;
SELECT CAST(2147483647 AS INT) + 1;
SELECT TRY_ADD(CAST(2147483647 AS INT),1);
```

後述の6行のCTEでも、全件CASTは全行、個別のCASTと除算は対象のidだけに絞って実行しました。上の短縮形も別に実行し、結果が一致しました。

| 試験 | 期待した結果 | Warehouse実測 |
|---|---|---|
| 全件CAST、id 3と5の個別CAST | CAST_INVALID_INPUT / 22018 | 3文とも一致 |
| id 2の除算 | DIVIDE_BY_ZERO / 22012 | 一致 |
| INTの加算 | ARITHMETIC_OVERFLOW / 22003 | 一致 |
| TRY_ADD | NULL | NULL |

文字列からINTに入らない数を変換したときは、加算の桁あふれとは異なるエラーでした。エラークラスだけでは、文字列の形式と値の範囲を区別できません。

## 変換した金額と元の文字列を並べる

```sql
WITH src(id,raw_amount,quantity) AS (
    VALUES (1,'100',2),(2,'200',0),(3,'ABC',5),
           (4,NULL,2),(5,'2147483648',1),(6,'-50',2)
), parsed AS (
    SELECT *, TRY_CAST(raw_amount AS INT) AS amount
    FROM src
), rated AS (
    SELECT *, TRY_DIVIDE(amount,quantity) AS unit_price
    FROM parsed
)
SELECT id,raw_amount,quantity,amount,unit_price,
    CASE
        WHEN raw_amount IS NULL THEN 'missing'
        WHEN amount IS NULL AND TRY_CAST(raw_amount AS BIGINT) IS NOT NULL THEN 'out_of_int'
        WHEN amount IS NULL THEN 'invalid'
        WHEN quantity IS NULL THEN 'missing_quantity'
        WHEN quantity=0 THEN 'zero_quantity'
        ELSE 'ok'
    END AS quality
FROM rated ORDER BY id;
```

次の表はidごとの期待値と一致した実測値です。金額と単価を個別に選択した結果も同じでした。

| id | 変換後の金額 | 単価 | quality |
|---|---:|---:|---|
| 1 | 100 | 50 | ok |
| 2 | 200 | NULL | zero_quantity |
| 3 | NULL | NULL | invalid |
| 4 | NULL | NULL | missing |
| 5 | NULL | NULL | out_of_int |
| 6 | -50 | -25 | ok |

id 2の金額は変換できています。この行をまるごと除くと、数量0の影響が金額の集計にも及びます。

数量の欠損も別に試しました。6行のVALUESに `(7,'100',NULL)` を足し、`WHEN quantity IS NULL` の行を削ると、id 7は単価NULLなのに `ok` でした。掲載した条件を戻すと `missing_quantity` になりました。この追加行は平均の計算に含めていません。

今回の金額は整数を想定しています。`SELECT TRY_CAST('100.50' AS INT), TRY_CAST('100.50' AS DECIMAL(10,2))` の実測は順にNULL、100.50でした。小数を含む金額では必要な精度と小数桁数を決めてください。

ここでの `out_of_int` はBIGINTに収まる整数を前提にしています。BIGINTにも収まらない整数文字列は `invalid` に含まれます。複数の問題が重なるとCASEの最初の条件だけが残るため、実務で同時に集計したいエラーには個別のフラグを持たせます。負の金額を返品として認めるかも別の業務ルールです。

## 平均が半分になる理由

同じWITH句を残し、最後のSELECTを次のように置き換えます。

```sql
SELECT
    COUNT(*) AS n,
    COUNT(amount) AS valid_amount_count,
    SUM(amount) AS amount_sum,
    COUNT_IF(raw_amount IS NULL) AS missing_count,
    COUNT_IF(raw_amount IS NOT NULL AND amount IS NULL) AS failed_count,
    COUNT(unit_price) AS valid_price_count,
    SUM(unit_price) AS price_sum,
    AVG(amount) AS avg_amount,
    AVG(COALESCE(amount,0)) AS avg_amount_all,
    AVG(unit_price) AS avg_price,
    AVG(COALESCE(unit_price,0)) AS avg_price_all,
    AVG(CASE WHEN raw_amount IS NOT NULL THEN COALESCE(amount,0) END) AS avg_known
FROM rated;
```

元のNULLは1件、元がNULLでない変換失敗は2件でした。合計と平均は次の期待値どおりです。平均は小数第2位まで表示しています。

| 指標 | 有効件数 | 合計 | 有効値の平均 | 0補完後の平均 |
|---|---:|---:|---:|---:|
| 金額 | 3 | 250 | 83.33 | 41.67 |
| 単価 | 2 | 25 | 12.50 | 4.17 |

金額の合計はどちらも250です。AVGはNULLを除くので分母が3になり、COALESCEで0を入れると分母が6になります。一方、最後の列 `avg_known` は元の欠損を除外し、変換失敗だけを0にします。こちらの実測は250を5で割った50.00でした。

単価の平均は各行の単価の単純平均で、数量で加重した値とは異なります。

## NotebookでANSIを無効にするとどうなるか

別の対照試験として、AWSのServerless Jobs（DBR 19.19.x、Spark 4.2.0）で専用のNotebookセッションを使いました。初期値は true で、通常の演算とTRY系関数など10項目はWarehouseと同じ結果でした。

次にセッション内だけで設定を切り替えました。以下は実行したコードから表示部分を短くした例です。

```python
# 専用のNotebookセッション限定。共有セッションでは実行しない。
original = spark.conf.get("spark.sql.ansi.enabled")
try:
    spark.conf.set("spark.sql.ansi.enabled", "false")
    sql = "SELECT CAST('ABC' AS INT), 200 / 0, CAST(2147483647 AS INT) + 1"
    print(list(spark.sql(sql).first()))
finally:
    spark.conf.set("spark.sql.ansi.enabled", original)
    print("restored", spark.conf.get("spark.sql.ansi.enabled"))
```

結果は順に `NULL`、`NULL`、`-2147483648` でした。上限を超えた加算は負数として集計に入ってしまいます。欠損の件数だけを監視していても気づけません。最後に設定が true に戻ったことを確認しました。Warehouseで無効にした場合の結果は今回測っていません。

## まとめ

ゼロ除算とINT加算の桁あふれは別のエラークラスでした。文字列の形式不正とINTの範囲超過はどちらも `CAST_INVALID_INPUT` なので、入力値も調べる必要があります。

変換できた金額の平均を求めるなら、NULLを残してAVGを使い、有効件数、欠損件数、変換失敗件数を併記します。不明な金額も0と数える定義なら、集計時にCOALESCEを使います。取り込み時に元の文字列を残しておけば、欠損の問い合わせと型の見直しを分けて進められます。

## 参考資料

- [SQL Warehouseの作成と権限](https://docs.databricks.com/aws/en/compute/sql-warehouse/create)
- [Databricks SQL ANSI enablement guide](https://kb.databricks.com/dbsql/databricks-sql-ansi-enablement-guide)
- [ANSI_MODE](https://docs.databricks.com/aws/en/sql/language-manual/parameters/ansi_mode)
- [try_cast](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_cast)
- [try_divide](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_divide)
- [try_add](https://docs.databricks.com/aws/en/sql/language-manual/functions/try_add)

#Databricks #SQL #データ品質 #データエンジニアリング #ANSI
