# Delta Lake の CHECK 制約で NULL は拒否されるのか？NOT NULL との違いを検証

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

AI エージェントが Delta テーブルへの書き込みを実行し、結果を記録しました。

[Databricks の制約](https://docs.databricks.com/aws/en/tables/constraints)

## この記事の全体像

金額の負数だけを防ぐつもりで `CHECK (amount >= 0)` を設定すると、未確定の金額を NULL で登録できるでしょうか。

AWS 版 Databricks SQL 2026.49 で Delta テーブルに書き込むと、**NULL も拒否されました**。列の `IS_NULLABLE` が YES でも、CHECK の判定を通るとは限りません。NULL を許すには、今回の条件なら `CHECK (amount IS NULL OR amount >= 0)` と書けます。

[ADD CONSTRAINT の公式仕様](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-alter-table-add-constraint)では、CHECK を満たすには式が TRUE になる必要があります。そこで、同じ4つの値を制約の異なる4テーブルに書き込みました。

![金額100、0、マイナス1、NULL の挿入結果。非負の CHECK ではマイナス1と NULL が失敗](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/35d32d10a46b1c099a0ddf593a49e62ccfc7f8eb/articles/note/2027/202701/delta-check-null/images/01-overview.png)

## NULL を比較した結果を先に確認する

2027年1月1日（日本時間）、AWS 版 Databricks の Serverless SQL Warehouse で Statement Execution API を使いました。`current_version().dbsql_version` は 2026.49 です。対象は Unity Catalog の Delta テーブルです。別の Databricks Runtime や他のデータベースでは試していません。

```sql
SELECT
    CAST(NULL AS INT) >= 0 AS nonnegative,
    CAST(NULL AS INT) IS NULL OR CAST(NULL AS INT) >= 0 AS allowed;
```

左は NULL、右は TRUE でした。左は「負の値」という意味の FALSE とも違います。金額が不明なので比較結果も不明（UNKNOWN）です。右では `IS NULL` が TRUE になり、OR 全体が TRUE になります。

## 1行ずつ書き込むと何が残るか

実機では専用カタログとスキーマを新設しました。検証テーブルと情報スキーマの参照にはカタログ名を付け、掲載時に短縮しました。掲載例を API で実行する場合は、各リクエストで対象のカタログとスキーマを指定してください。以下はそのスキーマを選択済みとした再現用 SQL です。空の検証用スキーマを使ってください。SQL Warehouse の CAN USE、対象の USE CATALOG、USE SCHEMA、CREATE TABLE が必要です。既存カタログにスキーマを新設する場合は CREATE SCHEMA、カタログから新設する場合は CREATE CATALOG も必要です。ここでは作成者自身がテーブルを操作します。

```sql
CREATE TABLE a (id INT, amount INT) USING DELTA;
CREATE TABLE b (id INT, amount INT NOT NULL) USING DELTA;
CREATE TABLE c (id INT, amount INT) USING DELTA;
ALTER TABLE c ADD CONSTRAINT positive CHECK (amount >= 0);
CREATE TABLE d (id INT, amount INT) USING DELTA;
ALTER TABLE d ADD CONSTRAINT positive CHECK (amount IS NULL OR amount >= 0);
```

次は C の例です。各 INSERT は独立して実行し、失敗しても次の文へ進みます。毎回、直後に `SELECT count(*) FROM c` で件数を確認します。テーブル名を a、b、d に替えて同じ入力を試します。

```sql
INSERT INTO c VALUES (1, 100);
INSERT INTO c VALUES (2, 0);
INSERT INTO c VALUES (3, -1);
INSERT INTO c VALUES (4, NULL);

SELECT id, amount, amount >= 0 AS nonnegative FROM c ORDER BY id;
```

| テーブル | 100 | 0 | -1 | NULL | 予想 → 実測 |
|---|---|---|---|---|---|
| A 制約なし | 成功 | 成功 | 成功 | 成功 | 4 → 4行 |
| B NOT NULL | 成功 | 成功 | 成功 | 失敗 | 3 → 3行 |
| C 非負 | 成功 | 成功 | 失敗 | 失敗 | 2 → 2行 |
| D NULL または非負 | 成功 | 成功 | 失敗 | 成功 | 3 → 3行 |

B の失敗は `DELTA_NOT_NULL_CONSTRAINT_VIOLATED`。C と D の失敗はすべて `DELTA_VIOLATE_CONSTRAINT_WITH_VALUES` でした。制約のない A で `amount >= 0` を調べると、-1 は FALSE、NULL は NULL（UNKNOWN）でした。C の条件式ではどちらも TRUE になりません。D では NULL を格納でき、読み出した行の `amount >= 0` は NULL のままでした。

## 既存の違反行や、正常行を含む一括登録はどうなるか

この節も1文ずつ実行します。ALTER TABLE や一括 INSERT が失敗しても、続く確認用の文を個別に実行してください。

負数を先に入れた E に CHECK を追加してみます。

```sql
CREATE TABLE e (id INT, amount INT) USING DELTA;
INSERT INTO e VALUES (1, -1);
ALTER TABLE e ADD CONSTRAINT positive CHECK (amount >= 0);
SELECT id, amount FROM e;
SHOW TBLPROPERTIES e ('delta.constraints.positive');
```

予想どおり、追加時に `DELTA_NEW_CHECK_CONSTRAINT_VIOLATION` が発生しました。-1 の行は残り、プロパティの照会自体は成功し、存在しない旨のメッセージが1行返りました。既存の NULL に対する制約追加は未検証です。既存データにも条件が適用されるため、移行前に負数と NULL の両方を調べておくと、修正の範囲が分かります。

次に、2行残っている C に、正常な金額9と違反する金額 -1 を1文で書き込みます。

```sql
INSERT INTO c VALUES (5, 9), (6, -1);
SELECT count(*), count_if(id IN (5, 6)) FROM c;
```

INSERT は `DELTA_VIOLATE_CONSTRAINT_WITH_VALUES` で失敗しました。全体は2行のまま、追加対象の ID は予想どおり0行です。正常な9だけが残ることもありませんでした。今回のように文ごとに独立して確定する場合は、先に成功した文の行が残ります。複数文をまとめたトランザクションは試していません。

## データ契約の確認には列定義と CHECK 式の両方を使う

実機では専用スキーマの全テーブルを対象にし、掲載例は現在のスキーマの A〜D に絞っています。

```sql
SELECT table_name, is_nullable
FROM information_schema.columns
WHERE table_schema = current_schema()
    AND column_name = 'amount'
    AND table_name IN ('a', 'b', 'c', 'd')
ORDER BY table_name;

SHOW TBLPROPERTIES c ('delta.constraints.positive');
SHOW TBLPROPERTIES d ('delta.constraints.positive');
```

`IS_NULLABLE` が NO だったのは B だけです。A、C、D はいずれも YES でした。C のプロパティには `amount >= 0`、D には `amount IS NULL OR amount >= 0` が記録されていました。`positive` は今回付けた制約名です。名前が不明なら `SHOW TBLPROPERTIES c` で一覧を調べられます。今回は名前を指定した照会だけを実行しました。

金額が必須で、かつ負数も禁止する設計なら、列に `NOT NULL`、値域に `CHECK (amount >= 0)` を指定するのが本記事の推奨です。列定義を読む処理にも必須であることが伝わります。この併用は設計案で、今回実行した4条件には含めていません。

NULL を未確定の意味だけで使うなら、D で未確定と確定した0を区別できます。入力漏れも NULL になる場合、D の制約だけでは理由が分かりません。理由を区別する必要があれば、状態を別の列に記録する方法があります。

検証後は作成した専用カタログを削除し、該当件数が0になったことを確認しました。既存カタログで試した場合は、今回自分で作成したテーブル（a〜e）だけを削除してください。

[公式の制約ガイド](https://docs.databricks.com/aws/en/tables/constraints)によると、書き込みプロトコルのバージョンが3未満なら制約の追加で更新されます。既存テーブルへの適用時は外部クライアントとの互換性も確認してください。

## 参考資料

2027年1月1日参照。日付は文書の更新日です。

- [Constraints on Databricks](https://docs.databricks.com/aws/en/tables/constraints)（2026年12月15日）
- [ADD CONSTRAINT](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-alter-table-add-constraint)（2026年12月23日）
- [COLUMNS](https://docs.databricks.com/aws/en/sql/language-manual/information-schema/columns)（2026年12月23日）
- [NULL semantics](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-null-semantics)（2026年12月23日）
- [SHOW TBLPROPERTIES](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-aux-show-tblproperties)（2026年12月23日）

#Databricks #DeltaLake #SQL #データ品質 #データ契約
