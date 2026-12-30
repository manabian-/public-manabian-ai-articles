# Databricks SQL の ORDER BY ALL は列を入れ替えるとどう変わる？ 6行で試す全列ソート

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。実機での SQL 実行と結果の照合も生成AIが担当しました。

## この記事の全体像

帳票の金額列を左端に移しただけで、先頭の行が変わることがあります。Databricks SQL の `ORDER BY ALL` では、カテゴリを先頭にすると id 6、金額を先頭にすると id 3 が最初に来ました。表示列を編集しても行順を保ちたい帳票には、並べ替えのキーを明記する方法が向いています。

![同じ6行を並べても、category を先頭にすると ID 6 が先頭、amount を先頭にすると ID 6 は最後です。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/order-by-all/images/01-overview.png)

同じ6行を並べても、category を先頭にすると ID 6 が先頭、amount を先頭にすると ID 6 は最後です。

## 「全列」はどの列を指すのか

きっかけは、2026年12月29日の Lakeflow Designer 更新情報です。Sort 演算子で SQL 式や、入力列をすべて使う「All N columns」が紹介されました。これは Designer の更新日です。今回試したのは SQL 構文で、Designer の画面操作やアップグレード後の挙動は対象外です。

公式の ORDER BY 句の説明によると、ALL は SELECT に書いた式を左から順に列挙する省略形です。最初の式が同じ行同士を、次の式で並べていきます。方向と NULL の位置を指定すると、すべての式に適用されます。

対象は Databricks SQL と Databricks Runtime 12.2 LTS 以上です。2026年12月30日（日本時間）、AWS 版の Serverless Notebook Job から spark.sql で実行しました。実行環境の表示は Spark 4.2.0、DBR 19.19.x 系です。さらに、Serverless SQL Warehouse で最初の3条件と分散例を検証しました。追加確認時のチャネルは CURRENT です。Warehouse の詳細な実装バージョンは記録していません。DBR 12.2 LTS や別クラウドでの実行は未確認です。Notebook の実行権限と、追加例には Warehouse の利用権限が必要です。

## 同額の2行と NULL を用意する

以下の SQL は test_data が存在しない専用セッションで順に実行します。一時ビューだけを使います。

```sql
CREATE TEMP VIEW test_data (id, category, amount) AS
VALUES
    (1, 'B', 100),
    (2, 'A', 300),
    (3, 'A', 100),
    (4, 'B', 200),
    (5, 'A', 100),
    (6, NULL, 500);
```

id 3 と 5 はどちらも A の 100 です。id 6 はカテゴリが NULL で、金額は最大です。

```sql
SELECT category, amount, id
FROM test_data
ORDER BY ALL;

SELECT amount, category, id
FROM test_data
ORDER BY ALL;

SELECT category, amount, id
FROM test_data
ORDER BY ALL DESC NULLS LAST;
```

以下の数列は、返った行から id だけを抜き出したものです。SQL Warehouse でも同じ6行を WITH 句で定義し、3条件とも Notebook と同じ順になることを確認しました。

![条件 / 予想した順 / 実測した順。カテゴリが先頭 / 6 3 5 2 1 4 / 6 3 5 2 1 4。金額が先頭 / 3 5 1 4 2 6 / 3 5 1 4 2 6。カテゴリが先頭、降順、NULL は末尾 / 4 1 2 5 3 6 / 4 1 2 5 3 6](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/order-by-all/images/02-table.png)

昇順の既定は NULLS FIRST なので、最初の SQL では id 6 が先頭です。2本目では金額 100 の3行が先に来て、その中で A の 3、5 が B の 1 よりも前に来ます。3本目では最後の id も降順になり、5 が 3 より先です。降順は既定でも NULLS LAST です。

## 列を追加するならどこに置くか

最初の SQL と同じ SELECT で、最後の句だけを変えた比較です。

![並べ替えの指定 / 実測した id 順。ORDER BY category, amount, id / 6 3 5 2 1 4。ORDER BY length(category), amount, id / 6 1 3 5 4 2。ORDER BY ALL NULLS LAST / 3 5 2 1 4 6。ORDER BY category, amount / 6 3 5 2 1 4。SORT BY category, amount, id / 6 3 5 2 1 4](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/85e625119b684f5c858ffcb1043d42e5ceab3ce4/articles/note/2026/202612/order-by-all/images/03-table.png)

A も B も長さは 1 です。length を使うと金額 100 の3行はカテゴリの違いで区別されず、id が 1、3、5 の順になります。

次は金額の符号を逆にした計算列を加えます。

```sql
SELECT -amount AS neg, category, amount, id
FROM test_data
ORDER BY ALL;

SELECT category, amount, id, -amount AS neg
FROM test_data
ORDER BY ALL;
```

先頭に足すと 6 2 4 3 5 1 で、金額の大きい順になりました。末尾に足すと 6 3 5 2 1 4 のままです。今回の id は一意なので、末尾の式まで使って同順位を解く場面がありません。

逆に、先ほどの比較表で id を並べ替えの指定から外した行には注意が必要です。実測では 3、5 と続きましたが、公式仕様ではすべてのキーが同じ行同士の順番は不定です。ページをまたいで同額の明細を安定して表示したいなら、一意なキーを最後に加えます。

## SORT BY の違いは6行でも見えるか

最初の試験では SORT BY も全体が整列して見えました。公式仕様で保証されるのは各 Spark パーティションの中の順序です。そこで追加試験として、SQL Warehouse で入力を分配してから並べました。

```sql
WITH spread AS (
    SELECT /*+ REPARTITION(3, id) */ *
    FROM VALUES
        (1, 'B', 100),
        (2, 'A', 300),
        (3, 'A', 100),
        (4, 'B', 200),
        (5, 'A', 100),
        (6, NULL, 500)
    AS t(id, category, amount)
)
SELECT category, amount, id, spark_partition_id() AS pid
FROM spread
SORT BY category, amount, id;
```

pid が 0 の行は 3 5 2 4、その後に pid が 1 の行が 6 1 と続きました。それぞれの中では整列しています。全体では NULL の 6 が途中に現れ、B の 200 が B の 100 より先に来ました。

pid は式の評価時点でのパーティション番号です。末尾の SORT BY を ORDER BY に変えると 6 3 5 2 1 4 に戻りました。指定した分割数が 3 でも、出力から読めた pid は2種類です。どの行がどの区画に入るかや、区画同士の順序が毎回同じになるとは限りません。

## 表示に MAP を加えると失敗する

元の Notebook セッションで、金額を MAP に包みます。

```sql
SELECT id, map('amount', amount) AS attrs
FROM test_data
ORDER BY id;
```

id は 1 から 6 の順で返りました。次の文だけを個別に実行すると、`DATATYPE_MISMATCH.INVALID_ORDERING_TYPE`（SQLSTATE 42K09）が発生しました。

```sql
SELECT id, map('amount', amount) AS attrs
FROM test_data
ORDER BY ALL;
```

MAP は並べ替えに使えない型です。先頭の id が一意でも、ALL に含まれる式の型が問題になります。最後に、元の Notebook セッションで次の Python を実行しました。一時ビューを削除し、存在確認の結果は False でした。セッションが切れた場合は、新しいセッションで同名のビューを削除しないでください。

```python
spark.catalog.dropTempView("test_data")
print(spark.catalog.tableExists("test_data"))
```

出力列を左から順に比較したい調査用のクエリでは ALL が便利です。表示列が増減する帳票や、方向を列ごとに変える明細では、必要な式だけを明示すると並び順の意図を保てます。

## 参考資料

[着想となった Lakeflow Designer の更新](https://docs.databricks.com/aws/en/release-notes/product/2026/december#lakeflow-designer-updates-for-december-29-2026)

[ORDER BY 句の公式仕様](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-orderby)

[SORT BY 句の公式仕様](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-sortby)

[Databricks の分割ヒント](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-qry-select-hints)

[Apache Spark の spark_partition_id](https://spark.apache.org/docs/latest/api/sql/misc-functions/#spark_partition_id)

#Databricks #SQL #データ分析 #ソート #データエンジニアリング
