# Azure Databricks の FILE 型を試す。Delta の FILE EXTERNAL と BLOB で 8 バイトのファイルを読み書きする

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Azure Databricks の FILE 型の検証記事です。

[Databricks 公式ブログ「Introducing the FILE Type」](https://www.databricks.com/blog/introducing-file-type-native-column-type-multimodal-data)

[Microsoft Learn「FILE type」](https://learn.microsoft.com/en-us/azure/databricks/sql/language-manual/data-types/file-type)

## この記事の全体像

Azure Databricks で 8 バイトのテキストファイルを読み込み、Delta テーブルの FILE EXTERNAL 列には元ファイルへの参照を、BLOB 列にはコピーを保存しました。どちらからも本文を読み戻せましたが、doc.size は前者で NULL、後者で 8 でした。read_files の file 列から Delta テーブルを作ると、列の型は FILE EXTERNAL になりました。

![同じファイルを FILE EXTERNAL 列と BLOB 列に書き込んだ結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/2daed14c11b64b61ab5473af788fa6874b267df6/articles/note/2027/202701/azure-file-basics/images/01-overview.png)

図の doc は、両方のテーブルで使った列名です。

## 8 バイトのテキストファイルを用意する

Azure Databricks のサーバーレスノートブックで、Unity Catalog のマネージドボリュームとマネージドテーブルを使いました。列の型を指定する検証と、SELECT の結果からテーブルを作る検証は、別々のカタログに同じ内容のファイルを用意して実行しました。

掲載コードではカタログ名とスキーマ名を例示用に統一し、既存のテーブルを置き換えないように CREATE OR REPLACE TABLE を CREATE TABLE に変更しています。

Microsoft Learn によると、サーバーレスノートブックでは環境バージョン 6 以降が必要です。BLOB を試す場合は、Unity Catalog のデフォルトストレージを使わないカタログを用意します。

ここでは demo カタログに検証専用の lab スキーマがあるものとします。まず、SQL セルで空のボリュームを作成します。

```sql
CREATE VOLUME demo.lab.samples;
```

次に、Python セルで改行を含まない 8 文字の ASCII 文字列を保存します。

```python
dbutils.fs.put("/Volumes/demo/lab/samples/demo.txt", "file-123")
```

## read_files で型と本文を確認する

SQL の read_files で format に 'file' を指定すると、結果の file 列にファイルへの参照が入ります。typeof で列の型を調べ、CAST でテキストに変換して本文を読みます。

```sql
SELECT
  typeof(file) AS dtype,
  file.size AS bytes,
  CAST(file AS STRING) AS txt
FROM read_files('/Volumes/demo/lab/samples/', format => 'file');
```

![read_files の結果は file external、None、file-123](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/2daed14c11b64b61ab5473af788fa6874b267df6/articles/note/2027/202701/azure-file-basics/images/02-input.png)

実行結果の画像は、ノートブックで SQL の結果を Python から表示したものです。None は SQL の NULL に対応します。

型は file external、本文は file-123 でした。ここで気になったのが、8 を期待していた bytes に None が返ったことです。

## Delta テーブルに FILE EXTERNAL 列と BLOB 列を作る

列の型を FILE とだけ指定すると、CREATE TABLE の時点で FILE_TYPE_MISSING_QUALIFIER が返りました。

```sql
CREATE TABLE demo.lab.delta_plain (id INT, doc FILE) USING DELTA;
```

Delta テーブルでは、元ファイルを参照する列の型を FILE EXTERNAL、テーブル側でコピーを管理する列の型を BLOB として宣言します。

```sql
CREATE TABLE demo.lab.delta_external_ref
  (id INT, doc FILE EXTERNAL) USING DELTA;

CREATE TABLE demo.lab.delta_managed
  (id INT, doc BLOB) USING DELTA;

INSERT INTO demo.lab.delta_external_ref
SELECT 1, file FROM read_files('/Volumes/demo/lab/samples/', format => 'file');

INSERT INTO demo.lab.delta_managed
SELECT 1, file FROM read_files('/Volumes/demo/lab/samples/', format => 'file');
```

どちらも INSERT で渡す値は同じです。DESCRIBE TABLE で保存先の列の型を確認し、SELECT でサイズ、本文、URI の末尾を調べます。

```sql
DESCRIBE TABLE demo.lab.delta_external_ref;
DESCRIBE TABLE demo.lab.delta_managed;

SELECT id, doc.size AS bytes, CAST(doc AS STRING) AS txt,
       doc.uri LIKE '%/samples/demo.txt' AS source_path
FROM demo.lab.delta_external_ref;

SELECT id, doc.size AS bytes, CAST(doc AS STRING) AS txt,
       doc.uri LIKE '%/samples/demo.txt' AS source_path
FROM demo.lab.delta_managed;
```

![Delta の両テーブルの列の型と読み取り結果](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/2daed14c11b64b61ab5473af788fa6874b267df6/articles/note/2027/202701/azure-file-basics/images/03-delta.png)

FILE EXTERNAL 列では、本文は file-123、doc.size は NULL でした。source_path は True で、URI の末尾は /samples/demo.txt でした。

BLOB 列でも本文は file-123 でした。こちらは doc.size が 8 で、source_path は False でした。この判定で確認したのは URI の末尾が一致するかどうかだけです。

## file.size が NULL のときにバイト数を確認する

入力ファイルに戻り、同じ行で 3 つの値を比較しました。file.size は参照が持つサイズ、_metadata.file_size は読み取り元のファイルサイズです。さらに、本文をバイナリに変換して octet_length でバイト数を数えます。

```sql
SELECT
  file.size AS ref_size,
  _metadata.file_size AS object_bytes,
  octet_length(CAST(file AS BINARY)) AS actual_bytes
FROM read_files('/Volumes/demo/lab/samples/', format => 'file');
```

![ref_size は None、object_bytes と actual_bytes はともに 8](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/2daed14c11b64b61ab5473af788fa6874b267df6/articles/note/2027/202701/azure-file-basics/images/04-size.png)

ref_size は NULL でしたが、object_bytes と actual_bytes はどちらも 8 でした。仮にこの行の NULL を 0 バイトとして集計すると、8 バイト分を数え落とします。読み込み時にサイズを記録したい場合は、_metadata.file_size を別の列に残す方法があります。

## SELECT の結果からテーブルを作ると列の型はどうなるか

CREATE TABLE AS SELECT（CTAS）で、read_files が返す file 列をそのまま clip という名前で保存しました。

```sql
CREATE TABLE demo.lab.delta_clips USING DELTA AS
SELECT file AS clip
FROM read_files('/Volumes/demo/lab/samples/', format => 'file');

SELECT
  typeof(clip) AS dtype,
  clip.size AS ref_size,
  octet_length(CAST(clip AS BINARY)) AS actual_bytes,
  CAST(clip AS STRING) AS txt
FROM demo.lab.delta_clips;
```

![CTAS で作った clip 列は file external、サイズは None、本文は 8 バイト](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/2daed14c11b64b61ab5473af788fa6874b267df6/articles/note/2027/202701/azure-file-basics/images/05-ctas.png)

clip 列の型は file external でした。clip.size は NULL で、本文は 8 バイトの file-123 です。ファイルのコピーをテーブルで管理したい場合は、先に BLOB 列を定義してから INSERT します。

## Iceberg でも同じ列を作れるか

比較のため、まず INT 列だけのテーブルを使いました。Delta と Iceberg の両方でテーブルを作成し、書き込んだ 1 を読み戻せました。Iceberg でも doc FILE とだけ書くと FILE_TYPE_MISSING_QUALIFIER が返りました。続いて Iceberg で以下の 3 パターンを個別に試しました。

```sql
CREATE TABLE demo.lab.iceberg_external_ref
  (id INT, doc FILE EXTERNAL) USING ICEBERG;

CREATE TABLE demo.lab.iceberg_managed
  (id INT, doc BLOB) USING ICEBERG;

CREATE TABLE demo.lab.iceberg_clips USING ICEBERG AS
SELECT file AS clip
FROM read_files('/Volumes/demo/lab/samples/', format => 'file');
```

![Iceberg で FILE EXTERNAL 列を定義したときのエラーの抜粋](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/2daed14c11b64b61ab5473af788fa6874b267df6/articles/note/2027/202701/azure-file-basics/images/06-iceberg.png)

3 パターンともテーブルの作成時に FILE_TYPE_REQUIRES_DELTA_TABLE が返りました。今回の Azure Databricks 環境では、Iceberg の FILE 列への書き込みや読み戻しには進めませんでした。

## 検証結果のまとめ

![Delta と Iceberg で列の宣言方法ごとにテーブル作成の成否を比較](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/2daed14c11b64b61ab5473af788fa6874b267df6/articles/note/2027/202701/azure-file-basics/images/07-table.png)

Delta テーブルに元ファイルへの参照を残すなら、FILE EXTERNAL 列を定義するか、read_files の file 列から CTAS でテーブルを作成できます。コピーを管理する場合は BLOB 列を先に定義します。

今回の 8 バイトのファイルでは、参照の file.size が NULL でも、読み取り元の _metadata.file_size から 8 を取得できました。

## 参考資料

[Microsoft Learn「FILE type and unstructured data」](https://learn.microsoft.com/en-us/azure/databricks/unstructured/file)

[Microsoft Learn「Keep a file inventory of a volume up to date」](https://learn.microsoft.com/en-us/azure/databricks/unstructured/file-inventory)

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/azure-file-basics/README.md)

#AzureDatabricks #Databricks #DeltaLake #ApacheIceberg #SQL
