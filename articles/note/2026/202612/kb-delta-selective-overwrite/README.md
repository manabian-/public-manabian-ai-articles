# Delta Lake の REPLACE WHERE・REPLACE USING・REPLACE ON を比較する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks で Delta Lake の一部の行を上書きする3つの SQL 構文と、PySpark の `replaceWhere` を検証します。

[Databricks 公式ドキュメント｜Delta Lake の選択的上書き](https://docs.databricks.com/aws/en/delta/selective-overwrite)

## この記事の全体像

12月1日の売上を2行だけ送り直すと、その日に売れた別の明細は残るでしょうか。日付で置き換えると別の明細も消え、合計は1,350でした。id で置き換えるとその明細は残り、合計は1,550でした。

![4行・合計1,000 に id 1 と 5 を投入。INSERT INTO → 6行　合計 1,650。12月1日を置換 → 4行　合計 1,350。id で置換 → 5行　合計 1,550](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/9d2a3d943423103d3c118b37b10c610ad991164b/articles/note/2026/202612/kb-delta-selective-overwrite/images/01-overview.png)

同じ2行を再投入し、日付とIDのどちらで置換すると売上が残るかを比較します。

| 元の4行に対する操作 | 訂正対象の id=1 | 入力にない同日の id=2 | 初回の合計 |
|---|---|---|---|
| 単純追記（INSERT INTO） | 100 と 150 | 残る | 1,650 |
| 日付で置換（WHERE・USING・Writer） | 150 | 消える | 1,350 |
| id で置換（USING・ON） | 150 | 残る | 1,550 |

差額の200は id=2 の売上です。再送で二重計上が起きない方式でも、日付の全件が届く前提で部分的な訂正を渡すと、この売上が消えます。

## どの行を消してよいか

[Databricks Knowledge Base の事例](https://kb.databricks.com/en_US/delta-live-tables/handling-data-duplication-issues-with-databricks-autoloader-and-delta-lake-using-replacewhere) は、Auto Loader を使う処理で重複が発生した際、読み込み側に指定していた `replaceWhere` を書き込み側に移すよう説明しています。2024年9月12日は記事の最終公開日です。

今回はファイル取り込みやチェックポイントを使わず、書き込み先の Delta テーブルだけを比較します。重複の対照には単純追記を使います。過去の Auto Loader の事象自体を再現したわけではありません。

固定条件を指定する `REPLACE WHERE` は、入力にどのキーがあるかにかかわらず、条件に該当する既存行を置き換えます。`REPLACE USING` では、入力の指定列と等号で一致する既存行が対象です。`REPLACE ON` では、どの列をどう比較するかを式で指定できます。今回は入力自体に重複する id を含めていません。

## 実行環境と対応バージョン

2026年12月31日（JST）、AWS 上の Databricks Serverless の Python Notebook で実行しました。`current_version()` の `dbr_version` は 19.19.x 系、`dbsql_version` は NULL です。Unity Catalog で専用カタログを作成できる主体を使い、スキーマと非パーティションの Delta テーブル10個を作成し、読み書きしました。

再現にはメタストアの `CREATE CATALOG` 権限と、配下でのスキーマ・表の作成、参照、変更、削除ができる権限が必要です。終了後に専用カタログを削除し、同名の検索結果が空であることを確認しました。

再現コードは管理ストレージの指定を省略できる環境向けです。メタストアに管理ストレージがない場合は、[公式のカタログ作成手順](https://docs.databricks.com/aws/en/catalogs/create-catalog) に従い、権限のある管理ストレージの場所を指定してください。

2026年12月23日更新の AWS 向け資料では、SQL の WHERE は Databricks Runtime 12.2 LTS 以降、USING は 16.3 以降、ON は 17.1 以降で利用できます。

USING は 16.3〜17.1 ではパーティション表に限られ、全パーティション列を指定する必要があります。非パーティション表を使う今回の比較には 17.2 以降の動作が必要です。Python の `replaceWhere` は 9.1 LTS 以降です。

Databricks SQL の [2026年リリースノート](https://docs.databricks.com/aws/en/sql/release-notes/2026) では、USING と ON を含む 2026.32 が8月11日に Preview、8月24日に Current で展開開始となっています。これは SQL Warehouse の提供履歴です。SQL Warehouse では実行していません。旧 Runtime、別クラウドや別 Edition での比較はしていません。

## 同じ売上を6通りの方法で書き込む

合成データは売上明細の id、業務日、金額の順です。12月1日に id=1 の金額を100から150に訂正し、新たに id=5 の500を追加します。id=2 の200は訂正ファイルに含めません。

以下は Notebook の繰り返しをループにまとめた再現用の Python です。実測では各操作を個別のセルに分け、全行を取得しました。この短縮版は別途実行していません。未使用の専用カタログ名を選び、同名での並行実行を避けてください。最後に配下を含めて削除します。

```python
from pyspark.errors import PySparkException

catalog = "demo_delta_selective_overwrite"
ns = f"{catalog}.sales"
initial = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 100),
    (2, DATE '2026-12-01', 200),
    (3, DATE '2026-12-02', 300),
    (4, DATE '2026-12-03', 400)
AS v(id, business_date, amount)"""
updates = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 150),
    (5, DATE '2026-12-01', 500)
AS v(id, business_date, amount)"""
pred = "business_date = DATE '2026-12-01'"

# 既存のカタログがあれば、ここで失敗して停止します。
spark.sql(f"CREATE CATALOG {catalog}")
try:
    spark.sql(f"CREATE SCHEMA {ns}")
    for key, clause in [
        ("a", ""),
        ("b", f"REPLACE WHERE {pred}"),
        ("c", "REPLACE USING (business_date)"),
        ("d", "REPLACE USING (id)"),
        ("e", "AS t REPLACE ON (s.id = t.id)"),
        ("f", "writer"),
    ]:
        table = f"{ns}.sales_{key}"
        spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
        print(key, "initial", spark.table(table).orderBy("id").collect())
        for step, src in enumerate([updates, updates, updates + " WHERE false"], 1):
            if key == "f":
                spark.sql(src).write.mode("overwrite").option(
                    "replaceWhere", pred
                ).saveAsTable(table)
            else:
                source = f"({src}) AS s" if key == "e" else src
                spark.sql(f"INSERT INTO {table} {clause} {source}").collect()
            print(key, step, spark.table(table).orderBy("id", "amount").collect())

    # NULL 同士の照合を独立した3表で比較します。
    seed = "SELECT CAST(NULL AS INT) id, DATE '2026-12-01' business_date, 100 amount"
    change = "SELECT CAST(NULL AS INT) id, DATE '2026-12-01' business_date, 150 amount"
    for key, clause in [
        ("g", f"REPLACE USING (id) {change}"),
        ("h", f"AS t REPLACE ON (s.id = t.id) ({change}) AS s"),
        ("i", f"AS t REPLACE ON (s.id <=> t.id) ({change}) AS s"),
    ]:
        table = f"{ns}.sales_{key}"
        spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
        spark.sql(f"INSERT INTO {table} {clause}").collect()
        print(key, spark.table(table).orderBy("amount").collect())

    # 範囲外の日付を1件混ぜ、例外直後の売上を確認します。
    table = f"{ns}.sales_j"
    spark.sql(f"CREATE TABLE {table} USING DELTA AS {initial}")
    outside = updates + " UNION ALL SELECT 6, DATE '2026-12-02', 600"
    try:
        spark.sql(f"INSERT INTO {table} REPLACE WHERE {pred} {outside}").collect()
    except PySparkException as exc:
        print(exc.getCondition(), exc.getSqlState())
        if (exc.getCondition() or "").split(".")[0] != "DELTA_REPLACE_WHERE_MISMATCH":
            raise
    print("j", spark.table(table).orderBy("id").collect())
finally:
    spark.sql(f"DROP CATALOG {catalog} CASCADE")
    print(spark.sql(f"SHOW CATALOGS LIKE '{catalog}'").collect())
```

## 再送と空入力の実測

実行前は各表とも4行、合計1,000です。初回の直後に同じ2行をもう一度書き込み、その直後に同じ型の0行を渡しました。表の数値は行数と金額合計です。

| 書き方 | 初回の期待値 | 初回の実測 | 再送後 | 空入力後 |
|---|---|---|---|---|
| A 追記 | 6行 / 1,650 | 6行 / 1,650 | 8行 / 2,300 | 8行 / 2,300 |
| B WHERE 日付 | 4行 / 1,350 | 4行 / 1,350 | 4行 / 1,350 | 2行 / 700 |
| C USING 日付 | 4行 / 1,350 | 4行 / 1,350 | 4行 / 1,350 | 4行 / 1,350 |
| D USING id | 5行 / 1,550 | 5行 / 1,550 | 5行 / 1,550 | 5行 / 1,550 |
| E ON id | 5行 / 1,550 | 5行 / 1,550 | 5行 / 1,550 | 5行 / 1,550 |
| F Writer 日付 | 4行 / 1,350 | 4行 / 1,350 | 4行 / 1,350 | 2行 / 700 |

追記だけは初回から id=1 が2行になり、再送後は id=1 が3行、id=5 が2行になります。日付で置き換えた後の id は 1・3・4・5、id で置き換えた後は 1・2・3・4・5 でした。対象外の id=3 と4の金額は300と400のままです。初回と再送後の全行を比べると、今回の NULL を含まない入力では B〜F は各方式とも初回と再送後で内容が一致しました。

空入力後の差は、B・F が固定条件で12月1日を選ぶ一方で、C・D・E は入ってきたデータから置換対象を決めるためです。B・F は id=3 と4だけが残り、C・D・E は直前の全行を保持しました。再送後と空入力後も、各方式の期待値と実測値は一致しました。

## NULL の売上キー同士は一致するか

既存と入力の両方に、id が NULL の行をそれぞれ1件だけ用意しました。既存の金額は100、入力は150で、日付は共通です。

| 条件 | 期待した行数と合計 | 実測した金額 | 実測合計 |
|---|---|---|---|
| USING (id) | 2行 / 250 | 100、150 | 250 |
| ON で等号 | 2行 / 250 | 100、150 | 250 |
| ON で `<=>` | 1行 / 150 | 150 | 150 |

通常の等号で NULL 同士を比較しても真にならず、元の100が残りました。先ほどの再送結果を NULL のあるデータにそのまま当てはめると、既存行が残る可能性を見落とします。

## 範囲外の入力で元の売上はどうなるか

初期4行の別表で、12月1日の訂正データに id=6、12月2日、金額600の1行を加えました。12月1日だけを対象にした SQL の REPLACE WHERE は、実際に `DELTA_REPLACE_WHERE_MISMATCH.INVARIANT_VIOLATION`（SQLSTATE `44000`）で失敗しました。予想した親クラス `DELTA_REPLACE_WHERE_MISMATCH` と SQLSTATE は合いましたが、実測ではサブクラスまで返り、文字列の完全一致では差が1件出ました。

直後に読み直すと id=1〜4 の金額は順に100、200、300、400で、日付も含めて初期4行と一致しました。条件内の2行だけが反映された形跡もありません。

公式資料では、範囲外の行を拒否するのが既定の動作です。今回はこの制約の設定を変えていません。Classic コンピュートでは制約チェックを無効にできるため、書き込み側でも対象日を確認してください。

## 業務での使い分け

日次の確定ファイルなら、到着日と業務日を区別し、対象日の全件が揃ったことを確認してから固定条件で入れ替えます。未着と「正しく売上ゼロ」を区別できないときは書き込みを止めます。

日付列の USING では、別の日の明細が1件紛れるとその日まで置換対象になり得ます。これは等号比較の仕様から考えられるリスクで、今回の範囲外入力の実験は WHERE だけです。

個別明細の差し替えなら、変更されない一意の id を USING に指定します。今回の id=2 のように、入力にない明細は残ります。取消分をファイルから除いても削除にはならないので、別途取消処理が必要です。

複合キーの一部で NULL 同士を同一視する要件がある場合、ON で `s.shop = t.shop AND s.id <=> t.id` のように列ごとの条件を書けます。これは設計例で、複合キー自体は未検証です。NULL が別々の不明な明細を指すなら、同一視する前に隔離や採番を検討します。

## まとめ

日付で入れ替えるなら、その日の明細がすべて届くことを確かめます。明細の訂正なら、入力にない id を残せるキーを選びます。再送、空入力、NULL を別々に試すと、正常な初回書き込みだけでは分からない消失や重複が見えてきます。

## 参考資料

[Knowledge Base｜Auto Loader と Delta Lake の重複事例](https://kb.databricks.com/en_US/delta-live-tables/handling-data-duplication-issues-with-databricks-autoloader-and-delta-lake-using-replacewhere)

[Delta Lake の選択的上書き](https://docs.databricks.com/aws/en/delta/selective-overwrite)

[Databricks SQL 2026年リリースノート](https://docs.databricks.com/aws/en/sql/release-notes/2026)

[エラークラス DELTA_REPLACE_WHERE_MISMATCH](https://docs.databricks.com/aws/en/error-messages/error-classes#delta_replace_where_mismatch)

[Unity Catalog でカタログを作成する](https://docs.databricks.com/aws/en/catalogs/create-catalog)

#Databricks #DeltaLake #SQL #PySpark #データエンジニアリング
