# Databricks の CREATE OR REPLACE VIEW でビューと列のコメントは残るのか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks の Unity Catalog 管理ビューを再定義したときのコメントの扱いを調べる検証記事です。

[CREATE VIEW の構文とメタデータの扱い](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-view) ／ [Databricks SQL の変更履歴](https://docs.databricks.com/aws/en/sql/release-notes/2026)

## この記事の全体像

売上ビューを東部限定に切り替えると、説明文は残るでしょうか。Databricks SQL 2026.49 では、既定の置換と `COPY *` でビューと列のコメントが両方残りました。`NOCOPY *` と削除後の再作成では両方消えました。

![3行・合計600  →  East の2行・合計400。既定 または COPY * → ビューと列のコメントを保持。NOCOPY * または再作成 → どちらのコメントも消失。説明を明記して置換 → どちらも東部用の説明に変更](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9d2a3d943423103d3c118b37b10c610ad991164b/articles/note/2026/202612/kb-view-metadata-preservation/images/01-overview.png)

売上ビューを3行から東部の2行に絞り、ビューと列のコメントを別々に追います。

|入力と操作|返る id|ビューの説明|金額列の説明|
|---|---|---|---|
|初期の全地域|1・2・3|売上分析用ビュー|売上金額|
|A 既定、B `COPY *`|1・3|売上分析用ビュー|売上金額|
|C `NOCOPY *`、D 削除して再作成|1・3|なし|なし|
|E 新しい説明を明記|1・3|東部売上分析用ビュー|東部売上金額|

再定義後の行が同じでも、残る説明は3通りです。C と D で同じと確認したのは行とコメントに限ります。権限やタグは未検証です。

## 同じ2行でも、説明は正しいか

売上の合計が600から400になり、東部の2行だけが残りました。それでも「売上分析用ビュー」とだけ書かれていると、翌日このビューを見た人は東部限定だと気付けません。そこで、行と金額を確かめたうえで、ビューの説明と金額列の説明を別々に調べました。

## 仕様変更はいつからか

[Knowledge Base の予告](https://kb.databricks.com/en_US/dbsql/upcoming-change-to-create-or-replace-view-metadata-preservation) の最終公開日は2026年10月13日です。Databricks SQL のリリースノートには12月2日付で、ビューをその場で更新してメタデータを保持する変更が記載されています。KB は Serverless のノートブックやジョブも対象に挙げています。

12月23日更新の CREATE VIEW リファレンスで、Unity Catalog 管理ビューの既定値を調べました。末尾に SQL Warehouse でのコメントの実測を加えています。

|実行条件|句を省略|保持を明示|破棄を明示|
|---|---|---|---|
|Databricks Runtime 18 LTS|破棄|`COPY *`|`NOCOPY *`|
|Databricks Runtime 19 以降|保持|`COPY *`|`NOCOPY *`|
|Serverless SQL Warehouse 2026.49（コメント実測）|保持|`COPY *`|`NOCOPY *`|

ただし、governed tag は `NOCOPY *` でも残るとリリースノートに明記されています。

ここでの `*` は保持対象にできるメタデータ全体を指します。コメントだけを選ぶ構文はありません。両句は Unity Catalog 管理ビューの `OR REPLACE` に限って使えます。仕様書の対象は Databricks SQL と Runtime 18 LTS 以降で、当該節に Preview 表記はありません。

## 実行条件と手順

2026年12月31日（JST）、AI エージェントが AWS の既存の Serverless SQL Warehouse に Statement Execution API から SQL を送りました。`current_version()` の `dbsql_version` は 2026.49、`dbr_version` は NULL です。

別途、AWS の Serverless Jobs でも A〜E を実行しました。こちらの `dbr_version` は `19.19.x-aarch64-photon-scala2.13`、Spark は 4.2.0 で、全行と両コメントの結果は同じでした。Runtime 18 LTS は資料のみです。他の Warehouse 種別や更新チャネル、リージョンや Edition による差は調べていません。

専用カタログとスキーマを作成・削除できる主体を使いました。既存の検証用スキーマで試す場合、通常は `USE CATALOG`、`USE SCHEMA`、スキーマの `CREATE TABLE` が必要です。置換にはビューの所有権か `MANAGE` が必要で、置換者が新たな所有者になります。今回は同一主体で作成・置換しました。

次は実行した SQL を1ケースに整理した例です。空の検証専用スキーマを選び、同名オブジェクトがないことを確認してください。A〜E ごとに `sales_a` を別名に変え、初期化からやり直します。

```sql
CREATE VIEW sales_a
    (id, region, amount COMMENT '売上金額')
    COMMENT '売上分析用ビュー'
AS SELECT * FROM VALUES
    (1,'East',100),(2,'West',200),(3,'East',300)
    AS sales(id,region,amount);

SELECT * FROM sales_a ORDER BY id;
DESCRIBE TABLE EXTENDED sales_a;

CREATE OR REPLACE VIEW sales_a
AS SELECT * FROM VALUES
    (1,'East',100),(2,'West',200),(3,'East',300)
    AS sales(id,region,amount)
    WHERE region='East';

SELECT * FROM sales_a ORDER BY id;
DESCRIBE TABLE EXTENDED sales_a;
DROP VIEW sales_a;
```

B と C は置換時のビュー名の後、`AS` の前にそれぞれ `COPY *` と `NOCOPY *` を入れます。D は置換文の直前に `DROP VIEW sales_d;` を実行し、置換文の先頭を `CREATE VIEW` に変えます。E は置換時のビュー名と `AS` の間に次の定義を入れます。

```sql
(id, region, amount COMMENT '東部売上金額')
COMMENT '東部売上分析用ビュー'
```

実機では完全修飾名を使い、5ビューを最後に専用カタログごと削除しました。各回の `DESCRIBE TABLE EXTENDED` から、詳細情報の `Comment` 行と列一覧の `amount` 行のコメントを読み取ります。

## 期待値と実測

5ケースすべてで、初期状態は id 順に `(1, East, 100)`、`(2, West, 200)`、`(3, East, 300)` の3行、合計600でした。再定義後には中央の1行だけが消え、2行で合計400になりました。キーの重複や金額の NULL はありません。

比較に使った期待値は A・B で両方保持、C・D で両方消失、E で両方変更です。前後10回の観測について、全行、件数、合計、両コメントを実行後に機械照合し、すべて一致しました。C・D で「なし」とした内訳は、ビューの `Comment` 行が0件、列のコメント欄が SQL NULL です。

### D では存在確認の SQL が失敗

最初の試行でビューを削除した直後、別カタログのスキーマを指定した `SHOW VIEWS IN <catalog>.scenario LIKE 'sales_d'` が `CROSS_CATALOG_SCHEMA_REFERENCE_NOT_SUPPORTED`（SQLSTATE `0A000`）で失敗しました。失敗したのは削除後の確認です。

専用カタログを片付けてから全ケースをやり直し、D の削除と再作成の間に次の確認を挟みました。`<catalog>` と `<schema>` は実際に使った検証用のカタログ名とスキーマ名に置き換えます。実測時のスキーマ名は `scenario` です。

```sql
SELECT table_name
FROM <catalog>.information_schema.tables
WHERE table_schema='<schema>' AND table_name='sales_d';
```

結果は期待どおり0件でした。さらに、同じ確認文を削除の前後で実行し、1件から0件に変わることも確かめました。各試行とも後片付け後の `SHOW CATALOGS` で専用名が0件であることを確認しました。

### 新しい説明と COPY * を同時に指定したら

E は保持指定を省略したケースです。SQL Warehouse で追加の F として初期状態を作り直し、次のように `COPY *` も書きました。

```sql
CREATE OR REPLACE VIEW sales_f
    (id, region, amount COMMENT '東部売上金額')
    COMMENT '東部売上分析用ビュー'
    COPY *
AS SELECT * FROM VALUES
    (1,'East',100),(2,'West',200),(3,'East',300)
    AS sales(id,region,amount)
    WHERE region='East';
```

F も予想どおり合計400で、両方が E と同じ新しい説明になりました。片方のコメントだけを指定する場合や、列の構成が変わる場合は未確認です。

## 権限をリセットするつもりで再定義するとどうなるか

直接付与を消すために置換を使っていた場合、保持が既定の環境ではアクセスが残り得ます。一方、`NOCOPY *` を指定しても、親スキーマやカタログから継承する権限の付与元には手を加えていません。デプロイ前後で直接付与と継承元を分けて確認します。

さらに、リリースノートには `NOCOPY *` でも governed tag が残るとあります。このタグを付けた列をそのまま削除すると `CANNOT_DROP_TAGGED_COLUMN` が発生するという説明です。列の削除や改名を含む変更では、タグに依存するアクセス制御への影響を先に確認してください。

今回は検証専用の権限付与先や利用許可済みのタグを特定できなかったため、権限変更やタグの操作はしていません。これらは資料上の説明で、コメントの実測から推定した結果ではありません。

## まとめ

運用で既存の説明を引き継ぐなら、対応環境で `COPY *` を明示すると既定値への依存を減らせます。絞り込みで売上の対象が変わったときには、E のように説明も定義に含め、対象地域が伝わるかを確認してください。

## 参考資料

- [Knowledge Base の変更予告](https://kb.databricks.com/en_US/dbsql/upcoming-change-to-create-or-replace-view-metadata-preservation)
- [Databricks SQL リリースノート 2026年12月2日](https://docs.databricks.com/aws/en/sql/release-notes/2026)
- [CREATE VIEW](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-ddl-create-view)

#Databricks #UnityCatalog #SQL #データガバナンス #データエンジニアリング
