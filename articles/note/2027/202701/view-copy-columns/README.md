# CREATE OR REPLACE VIEW でコメントは消えなくなった？COPY と NOCOPY の動作を検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks の Unity Catalog 管理ビューを再定義したときに、ビューと列のコメントがどこまで残るかを調べる検証記事です。

[CREATE VIEW の構文と既定動作](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-view) ／ [Databricks SQL のリリースノート](https://docs.databricks.com/aws/en/sql/release-notes/2026)

## この記事の全体像

金額だけを変えた場合、指定なしと `COPY *` ではビューと列のコメントが残り、`NOCOPY *` では両方が消えました。列の変更は `COPY *` に絞って試しました。

売上ビューに手数料列を挿入して金額列が右にずれた場合と、金額列を一度削除して戻した場合で、同じ説明が残るでしょうか。Databricks SQL 2026.49 で毎回 `COPY *` を指定すると、位置が変わった金額列には説明が残り、削除後に同名で戻した金額列の説明は NULL になりました。

![金額列の位置を変えてもコメントは残るが、削除して再追加すると残らない](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/35d32d10a46b1c099a0ddf593a49e62ccfc7f8eb/articles/note/2027/202701/view-copy-columns/images/01-overview.png)

最終的な列名、順序、値はどちらも同じです。差が出たのは金額列のコメントでした。

## まず、金額だけを変えてみる

同じ定義の永続ビューを3個作り、金額を100から200に変更します。初期のビューコメントは `sales_v1`、金額列のコメントは `initial_amount` です。置換時にはどちらも書きません。

空の検証用スキーマを選び、以下の初期定義を `sales_a`、`sales_b`、`sales_c` の3つの名前で実行します。名前が既存のビューと重なる場合は中止してください。

```sql
CREATE VIEW sales_a (id, amount COMMENT 'initial_amount')
    COMMENT 'sales_v1'
AS SELECT 1 AS id, 100 AS amount;
```

初期状態を確認した後、ビューごとに指定を変えます。

```sql
CREATE OR REPLACE VIEW sales_a
AS SELECT 1 AS id, 200 AS amount;

CREATE OR REPLACE VIEW sales_b COPY *
AS SELECT 1 AS id, 200 AS amount;

CREATE OR REPLACE VIEW sales_c NOCOPY *
AS SELECT 1 AS id, 200 AS amount;
```

ビューのコメントは A と B で保持され、C で消えると予想しました。実測は予想と一致し、列のコメントにも同じ差が出ました。

|置換時の指定|amount の値|ビューのコメント|amount のコメント|
|---|---:|---|---|
|A 省略|200|sales_v1|initial_amount|
|B `COPY *`|200|sales_v1|initial_amount|
|C `NOCOPY *`|200|NULL|NULL|

## 金額列が2列目から3列目に移ったらどうなるか

ここからは B だけを使います。まず、コメントを明示して更新します。次に `id` と `amount` の間に手数料の `fee` を追加します。各文の直後で結果を確認します。

```sql
CREATE OR REPLACE VIEW sales_b
    (id, amount COMMENT 'revised_amount')
    COMMENT 'sales_v2' COPY *
AS SELECT 1 AS id, 200 AS amount;

CREATE OR REPLACE VIEW sales_b COPY *
AS SELECT 1 AS id, 5 AS fee, 200 AS amount;
```

1文目でビューの説明は `sales_v2`、金額列の説明は `revised_amount` に変わりました。2文目の後も `revised_amount` が付いていたのは3列目の `amount` です。元の位置に入った `fee` のコメントは NULL でした。

続いて `amount` を外し、直前と同じ3列に戻しました。

```sql
CREATE OR REPLACE VIEW sales_b COPY *
AS SELECT 1 AS id, 5 AS fee;

CREATE OR REPLACE VIEW sales_b COPY *
AS SELECT 1 AS id, 5 AS fee, 200 AS amount;
```

|操作後|返った値を列順に表示|ビューのコメント|amount のコメント|
|---|---|---|---|
|コメントを更新|1, 200|sales_v2|revised_amount|
|fee を追加|1, 5, 200|sales_v2|revised_amount|
|amount を削除|1, 5|sales_v2|列自体がない|
|amount を再追加|1, 5, 200|sales_v2|NULL|

最後の置換は正常に完了しました。ところが、説明も復元するつもりなら、この SQL では不十分です。削除直後のビューには引き継げる金額列がありません。以前の定義に戻す変更では、列の説明も明示しておくと、今回のような欠落を防げると考えられます。再追加と同時にコメントを指定する方法は未検証です。

## どこを確認すれば欠落に気付けるか

値、定義、コメントを置換前後で照合しました。以下は B の例です。[TABLES](https://docs.databricks.com/aws/en/sql/language-manual/information-schema/tables) と [COLUMNS](https://docs.databricks.com/aws/en/sql/language-manual/information-schema/columns) を結合すると、ビューの説明が残り、列の説明だけが消えた状態を確認できます。

```sql
SELECT * FROM sales_b;
SHOW CREATE TABLE sales_b;

SELECT t.table_name, t.comment AS view_comment,
       c.column_name, c.comment AS column_comment
FROM information_schema.tables AS t
JOIN information_schema.columns AS c
    USING (table_catalog, table_schema, table_name)
WHERE t.table_schema = current_schema()
    AND t.table_name = 'sales_b'
ORDER BY c.ordinal_position;
```

再追加後、`amount` の行は `sales_b | sales_v2 | amount | NULL` でした。`SHOW CREATE TABLE` にもビューの `COMMENT 'sales_v2'` だけが残りました。

## 実行条件と適用範囲

2027年1月1日（日本時間）、AI エージェントが AWS の Serverless SQL Warehouse（Current）で合成データを使って実行しました。`current_version()` は SQL 2026.49、DBR は NULL でした。別途 Serverless Jobs（DBR `19.19.x-aarch64-photon-scala2.13`）でも `CREATE OR REPLACE VIEW {view} AS SELECT 1 AS id, 200 AS amount`（`{view}` は検証ビューの完全修飾名）を実行し、100から200に変わった後も両コメントが残ることを確認しました。

[KB の変更予告](https://kb.databricks.com/dbsql/upcoming-change-to-create-or-replace-view-metadata-preservation) の最終公開は2026年10月13日です。SQL と [Serverless のリリースノート](https://docs.databricks.com/aws/en/release-notes/serverless/) には12月2日付で既定の保持動作が記載されています。12月23日は CREATE VIEW リファレンスの更新日です。

同リファレンスでは、両句は Databricks SQL と DBR 18 LTS 以降の Unity Catalog 管理ビューの置換に適用されます。該当節に Preview 表記はありません。DBR 18 LTS は省略時に破棄、DBR 19 以降は保持という仕様です。18 LTS は文献比較に限ります。全リージョンへの展開完了は確認していません。保持が必要なら対応環境で `COPY *` を明示し、変更後にコメントを確認してください。

既存スキーマでは通常、`USE CATALOG`、`USE SCHEMA`、スキーマ上の `CREATE TABLE` が必要です。[CREATE VIEW の OR REPLACE 節](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-view)によると、置換には所有権か `MANAGE` が必要で、置換した主体が所有者になります。今回は専用カタログとスキーマも作成・削除できる同一主体で実行しました。

[SQL のリリースノート](https://docs.databricks.com/aws/en/sql/release-notes/2026)によると、`NOCOPY *` はコメントに加えて付与済みの権限と通常のタグも削除します。例外として governed tag は保持され、付与された列をそのまま削除すると `CANNOT_DROP_TAGGED_COLUMN` になります。今回、権限やタグの変更、タグ付き列の削除は試していません。

#Databricks #DatabricksSQL #UnityCatalog #SQL #データガバナンス
