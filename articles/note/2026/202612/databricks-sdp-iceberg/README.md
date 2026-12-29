# Databricks SDP から Iceberg に追記できる？ PREVIEW で試した5種類の書き込み

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

Databricks の Lakeflow Spark Declarative Pipelines（SDP）から、Unity Catalog のマネージド Iceberg テーブルに追記するには、必ず `@dp.append_flow` を書く必要があるのでしょうか。

今回の検証環境では、**`PREVIEW` チャネルであれば、`@dp.append_flow` を書かなくても追記できました。** `@dp.table` に `format="iceberg"` を指定し、`spark.readStream` で読み込んだデータを返す方法です。`CURRENT` では、どちらの書き方もテーブルの作成段階で止まりました。

既存の行を更新したい場合はどうでしょうか。追記の2通りに加えて、AUTO CDC、REPLACE USING、REPLACE WHERE も試しました。

![PREVIEW で明示・暗黙の追記は成功。AUTO CDC、REPLACE USING、REPLACE WHERE は失敗。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/5e76339c7f664756774696db8f188e8c38b1842b/articles/note/2026/202612/databricks-sdp-iceberg/images/01-flows.png)

*図1　マネージド Iceberg テーブルへの書き込み結果*

この5種類のうち、成功したのは**ストリーミング入力を追記する2通り**でした。

## 最初に確認したのはパイプラインのチャネル

検証環境は AWS 上の Databricks Free Edition、Serverless SDP、Unity Catalog です。2026年12月29日（日本時間）に、パイプラインのリリースチャネルを変えて試しました。

Pipelines API でパイプラインを作成する際、`channel` に `CURRENT` または `PREVIEW` を指定しました。`CURRENT` では追記の2通りを別々のパイプラインで試し、どちらも次のエラーを受け取りました。

`MANAGED_ICEBERG_TABLE_NOT_SUPPORTED.CREATION_NOT_ENABLED`

このエラーが示すのは、そのパイプラインでマネージド Iceberg テーブルの作成が有効になっていないことです。書き込み方法の違いを調べるため、以降は作成に成功した `PREVIEW` で比較しました。

## 同じ入力を2通りの書き方で追記する

パイプラインの既定のカタログとスキーマに、入力用の Delta テーブル `sample_data` を用意します。入力用の SQL はパイプラインの外で実行します。以下の CREATE TABLE と INSERT は、実行時に `spark.sql` に渡した SQL からカタログ名とスキーマ名を省き、改行を整えたものです。掲載用の SQL は再実行していません。

```sql
CREATE TABLE sample_data USING DELTA AS
SELECT * FROM VALUES
    (1, 'A', 1),
    (2, 'B', 2)
AS t(id, val, seq);
```

次の Python コードを1つのパイプラインに登録し、初回の更新を実行しました。出力先を2つに分けているので、両方の結果を独立に確認できます。

```python
from pyspark import pipelines as dp

dp.create_streaming_table(name="explicit_append", format="iceberg")


@dp.append_flow(target="explicit_append")
def append_orders():
    return spark.readStream.table("sample_data")


@dp.table(name="implicit_append", format="iceberg")
def implicit_append():
    return spark.readStream.table("sample_data")
```

前半では、出力テーブルを先に作り、そこに書き込むフローを `@dp.append_flow` で定義しています。後半では、`@dp.table` がストリーミング DataFrame を返すことで、暗黙の追記フローが作られます。

初回の更新が終わったら、入力テーブルに次の1行を一度だけ追加します。

```sql
INSERT INTO sample_data VALUES (3, 'C', 3);
```

同じパイプラインで `full_refresh=false` の通常更新を実行します。さらに、入力に手を加えずもう一度更新します。各回の完了直後に、両方の出力テーブルのスナップショットを記録しました。

## 2行、3行、3行。何を見れば追記と分かるか

合計が3行になっただけでは、全件を書き直した場合と区別できません。そこで、Iceberg REST Catalog からテーブルのメタデータを取得し、前のスナップショットとのつながりと追加行数を調べました。

![初回は2行、1行追加後は3行。入力を変えずに再実行すると、3行のままでスナップショット ID も変化なし。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/5e76339c7f664756774696db8f188e8c38b1842b/articles/note/2026/202612/databricks-sdp-iceberg/images/02-snapshots.png)

*図2　各テーブルの行数とスナップショットの変化*

2回目は操作が `append`、追加が1行で、親 ID はそれぞれの初回のスナップショット ID と一致しました。3回目には新しいスナップショットが作られませんでした。

最後に SQL で全行を読むと、どちらの出力にも (1, A, 1)、(2, B, 2)、(3, C, 3) が1行ずつ残っていました。

### スナップショットの確認方法

Databricks ワークスペースの次のパスに、認証済みの GET リクエストを送ります。波括弧の部分は対象のカタログ名、スキーマ名、テーブル名に置き換えます。

```text
/api/2.1/unity-catalog/iceberg-rest/v1/catalogs/{catalog}/namespaces/{schema}/tables/{table}
```

応答の `metadata.snapshots` から、`snapshot-id` が `metadata.current-snapshot-id` と一致する要素を選びます。新しいスナップショットができたら、`parent-snapshot-id` を前回の ID と比較します。操作は `summary.operation`、追加行数は `summary.added-records`、合計行数は `summary.total-records` で確認できます。

**3回目に表示される `added-records` は 1 のままです。** これは2回目に追加した1行の記録です。同じスナップショットを二度数えないよう、まず ID が変わったかを確認します。

実行ログのランタイムイメージは、`CURRENT` の作成テストと `PREVIEW` の初回更新が 19.18.4、`PREVIEW` の2回目と3回目が 19.19.8 でした。バージョンを固定した比較ではありません。

## Iceberg なのに API では DELTA と表示された

Unity Catalog の Tables API で `data_source_format` を見ると、どちらの出力も `DELTA` でした。一方、同じ応答の `securable_kind` は `TABLE_DELTA_ICEBERG_MANAGED` です。そこで SQL と Iceberg REST Catalog でも形式を確認しました。

![Tables API は DELTA、SQL は ICEBERG、Iceberg REST Catalog のフォーマットバージョンは3。](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/5e76339c7f664756774696db8f188e8c38b1842b/articles/note/2026/202612/databricks-sdp-iceberg/images/03-format.png)

*図3　同じ出力テーブルを3つの方法で確認した結果*

SQL の `information_schema.tables` では、どちらも `table_type` が `MANAGED`、`data_source_format` が `ICEBERG` でした。Iceberg REST Catalog からは v3 のスナップショットを取得できました。

## 追記以外の3種類で返されたエラー

Databricks の公式資料では、マネージド Iceberg テーブルで次の3種類のフローはサポートされていません。`PREVIEW` でそれぞれ独立したパイプラインを作り、初期の2行を入力にして試しました。

### AUTO CDC で変更を適用する

```python
from pyspark import pipelines as dp

dp.create_streaming_table(name="cdc_result", format="iceberg")
dp.create_auto_cdc_flow(
    target="cdc_result",
    source="sample_data",
    keys=["id"],
    sequence_by="seq",
    stored_as_scd_type=1,
)
```

AUTO CDC は `id` をキーにして `seq` の順に変更を適用する SCD Type 1 で試しました。エラーは `MANAGED_ICEBERG_TABLE_NOT_SUPPORTED.AUTO_CDC_FLOW` でした。

### REPLACE USING でキーに対応する行を置き換える

```sql
CREATE STREAMING TABLE keyed_result
USING ICEBERG
FLOW REPLACE USING (id) SEQUENCE BY seq BY NAME
    SELECT id, val, seq FROM STREAM(sample_data);
```

REPLACE USING も `id` をキーに `seq` で順序を指定しました。こちらは `MANAGED_ICEBERG_TABLE_NOT_SUPPORTED.REPLACE_USING_FLOW` で失敗しました。いずれもエラーに対象のフロー名が明示されています。

### REPLACE WHERE は既定形式と比較した

```python
from pyspark import pipelines as dp


@dp.table(name="predicate_result", format="iceberg", replace_where="id >= 1")
def predicate_result():
    return spark.read.table("sample_data")
```

REPLACE WHERE だけは、`UNSUPPORTED_FEATURE.REPLACE_WHERE_ON_MANAGED_TABLE` というエラーでした。メッセージは「この操作はストリーミングテーブルでのみ使える」という内容です。

このメッセージだけでは、バッチ読み込みや条件式にも問題があるのか判断できません。そこで、出力名を変更し、`format="iceberg"` を外した次のコードで比較しました。

```python
from pyspark import pipelines as dp


@dp.table(name="predicate_delta", replace_where="id >= 1")
def predicate_delta():
    return spark.read.table("sample_data")
```

こちらの出力先は `STREAMING_TABLE` として登録され、初回の2件を書き込めました。既存行の置き換えまでは試していません。

バッチ読み込みと条件式は両方とも同じです。エラーの説明と比較結果を合わせると、Iceberg 指定時の出力先が REPLACE WHERE の要求するストリーミングテーブルとして扱われなかったことが、失敗の原因と考えられます。

## 実装を選ぶときの判断基準

1つのストリーミング入力をそのまま追記する場合、今回の例では `@dp.table` だけで足りました。出力先と書き込み処理を分けて定義するなら、`dp.create_streaming_table()` と `@dp.append_flow` を組み合わせられます。

更新や置換が必要な場合は、使いたいフローが出力先のテーブル種別に対応しているかを先に確認してください。今回、失敗を確認した範囲は上記の3種類です。マテリアライズドビューや、スナップショットから変更を取り込む AUTO CDC は検証対象に含めていません。

## 参考資料

[Databricks on AWS「Create managed Iceberg datasets」](https://docs.databricks.com/aws/en/ldp/managed-iceberg)

[Databricks on AWS「Batch processing with REPLACE WHERE flows」](https://docs.databricks.com/aws/en/ldp/flows-replace-where)

[Databricks on AWS「REPLACE USING flows」](https://docs.databricks.com/aws/en/ldp/flows-replace-using)
