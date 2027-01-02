# Databricks で大文字と小文字だけが違う2列を Delta テーブルに保存できるか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks で列名の大文字と小文字だけが違う DataFrame を参照し、Delta テーブルに保存する際の挙動を検証した記事です。

[Databricks 公式 KB での重複列の説明](https://kb.databricks.com/en_US/sql/dupe-column-in-metadata)

[Apache Spark 公式の DataFrame.toDF](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.toDF.html)

## この記事の全体像

`CustomerID` と `customerid` を含む DataFrame は作成できましたが、名前を指定した参照と Delta テーブルへの保存はそれぞれ異なるエラーになりました。列の並びを確認し、`toDF` で2列目を `customer_id_source` に変えると、保存先から元の2つの値を読み出せました。STRUCT の内部だけで名前が重複した場合にも、保存は失敗しました。

![CustomerID と customerid を含む DataFrame は作成できましたが、名前を指定した参照と Delta テーブルへの保存はそれぞれ異なるエラーになりました。列の並びを確認し、toDF で2列目を customer_id_source に変えると、保存先から元の2つの値を読み出せました。STRUCT の内部だけで名前が重複した場合にも、保存は失敗しました。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/delta-duplicate-columns/images/01-overview.png)

## 列を指定して読むときと保存するときの違い

公式 KB によると、Delta Lake は列名の大文字と小文字の表記を保持し、重複の判定では両者を区別しません。2つの ID に異なる値を入れても、列名が重複すると保存に失敗し、別名にすれば両方の値を残せると予想しました。

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/delta-duplicate-columns/images/02-table.png)

保存の成否も読み戻した値も予想どおりです。例外はいずれも `AnalysisException` でした。公式 KB の例はメタデータ更新時の重複を示す文面ですが、新規保存で得たのは列が存在するというエラーでした。[Databricks のエラー一覧](https://docs.databricks.com/aws/en/error-messages/error-classes)でも、参照の曖昧さと列の重複に別のコードが割り当てられています。

## ノートブックで再現する

2027年1月2日、Databricks on AWS の Serverless ジョブで実行しました。Spark の設定は変更していません。大文字と小文字の区別に関する設定値そのものは取得していません。`spark.version` は 4.2.0、[current_version()](https://docs.databricks.com/aws/en/sql/language-manual/functions/current_version) の `dbr_version` は 19.19.x-aarch64-photon-scala2.13 でした。

以下では作成済みの空の検証用スキーマを指定します。`ns` を自分の専用領域に置き換えてください。[Unity Catalog の権限](https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges/privileges)は `USE CATALOG`、`USE SCHEMA`、`CREATE TABLE` が必要です。作成者本人が読み取りと削除も行います。

### 1. 列名を指定せずに値を確認する

```python
ns = "your_catalog.your_empty_schema"
df = spark.createDataFrame([(1, 2, 100)], ["CustomerID", "customerid", "Amount"])
print(df.columns, list(df.first()))
```

列名は入力順に `CustomerID`、`customerid`、`Amount` で、値は順に 1、2、100 でした。

### 2. 参照と保存を独立に試す

```python
from pyspark.errors import AnalysisException

try:
    print(df.select("CustomerID").collect())
except AnalysisException as e:
    print(e.getErrorClass(), e.getSqlState(), str(e).splitlines()[0])

try:
    df.write.format("delta").saveAsTable(f"{ns}.original")
except AnalysisException as e:
    print(e.getErrorClass(), e.getSqlState(), str(e).splitlines()[0])
```

実測に合わせて使った [getErrorClass()](https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.errors.PySparkException.getErrorClass.html) は PySpark 4.0.0 以降非推奨です。

前者は `AMBIGUOUS_REFERENCE 42704`、後者は `COLUMN_ALREADY_EXISTS 42711` でした。列を選択せずに DataFrame 全体を渡しても保存できませんでした。

### 3. 位置で2列目を改名し、保存先を読み直す

```python
fixed = df.toDF("CustomerID", "customer_id_source", "Amount")
display(fixed)
fixed.write.format("delta").saveAsTable(f"{ns}.renamed")
saved = spark.table(f"{ns}.renamed")
print(saved.columns, [list(r) for r in saved.collect()])
display(saved)
```

![比較結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/1dd0bcc3e6003557a9eefb6aec10ab2673e7298b/articles/note/2027/202701/delta-duplicate-columns/images/03-table.png)

`toDF` は元の列数と同じ数の名前を順に受け取ります。保存先でも1列目に 1、2列目に 2 が入っていました。

### 4. STRUCT の中だけで重複させる

```python
nested = spark.sql(
    "SELECT named_struct('CustomerID',1,'customerid',2) AS customer,100 AS Amount"
)
print(nested.schema.simpleString(), nested.first())
try:
    nested.write.format("delta").saveAsTable(f"{ns}.nested")
except AnalysisException as e:
    print(e.getErrorClass(), e.getSqlState(), str(e).splitlines()[0])
```

この試験ではエラーが指す場所を確認しました。STRUCT 内を改名した場合との比較は行っていません。

最上位の列は `customer` と `Amount` です。先頭行は取得できましたが、保存時は `COLUMN_ALREADY_EXISTS 42711` となり、エラーは `customer.customerid` を指しました。

### 5. 保存できたテーブルを確認して片付ける

```python
print(
    [
        r.tableName
        for r in spark.sql(f"SHOW TABLES IN {ns}").collect()
        if not r.isTemporary
    ]
)
```

確認できた永続テーブルは `renamed` だけです。実機では専用カタログごと削除し、残数が0であることを確認しました。上の例を既存の検証用スキーマで試した場合は、今回作ったテーブルだけを削除します。

```python
spark.sql(f"DROP TABLE {ns}.renamed")
```

## 列順が変わる入力には注意する

手順3で `toDF` に渡すのは最上位の列名です。手順4のデータなら、指定できるのは `customer` と `Amount` に対応する2つの名前で、内部のフィールド名は指定できません。

位置での改名は、どの列がどの ID を表すかが分かるときに使えます。入力順が逆になれば、保存できても2つの ID の意味が入れ替わります。取り込み前に列の順序を確認し、保存先でも異なる値で照合するのがおすすめです。

今回は新規テーブルへの保存で確認しました。既存テーブルへの追記、他のバージョンや設定での動作は未検証です。保存処理の内部でどの段階がエラーを返したかも特定していません。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/delta-duplicate-columns/README.md)

#Databricks #DeltaLake #PySpark #UnityCatalog #データエンジニアリング
