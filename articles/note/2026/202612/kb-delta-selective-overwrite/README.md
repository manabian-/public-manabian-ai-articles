# Delta Lake の REPLACE WHERE・REPLACE USING・REPLACE ON を比較する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事では、Databricks 上の Delta Lake で、置換条件を変えたときにどの行が残るかを検証します。

[Databricks 公式ガイド｜Delta Lake の選択的上書き](https://docs.databricks.com/aws/en/delta/selective-overwrite)

[Databricks SQL リファレンス｜INSERT](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-dml-insert-into)

## この記事の全体像

12月1日の更新データに含まれない `id=2` は、上書き後も残るでしょうか。日付単位では消え、ID 単位では残りました。入力が0件のときは、同じ日付単位でも `REPLACE WHERE` は対象日の行を削除し、`REPLACE USING` は全行を保持しました。

![日付指定と入力キー照合で異なる置換範囲](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/01-overview.png)

固定した日付は入力が空でも有効です。入力から日付を取得する方式では、0件なら照合する日付もありません。

## 同じ日の2行のうち、更新に含まれるのは1行だけ

Databricks の Knowledge Base では、Auto Loader を使う処理で既存データに追記されてしまう事例を紹介しています。この事例では、読み込み側に `replaceWhere` を指定していました。対処は、Delta への書き込み時に `replaceWhere` を指定することです。

今回は静的なデータを Delta に書き込みました。Auto Loader のファイル検出やチェックポイントによる再処理の制御は検証していません。

2027年1月1日（日本時間）に Databricks Serverless Notebook（DBR 19.19.x、Spark 4.2.0）で、方式ごとに独立した非パーティションの Delta テーブルを作りました。以下は実行した入力定義と書き込み処理の抜粋です。各例の `table` は、それぞれ初期4行を入れた別の表を指します。

```python
seed = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 100),
    (2, DATE '2026-12-01', 200),
    (3, DATE '2026-12-02', 300),
    (4, DATE '2026-12-03', 400)
    AS v(id, business_date, amount)"""
updates = """SELECT * FROM VALUES
    (1, DATE '2026-12-01', 150),
    (5, DATE '2026-12-01', 500)
    AS v(id, business_date, amount)"""
predicate = "business_date = DATE '2026-12-01'"
```

各方式で未使用の表名を `table` に設定し、次の処理で初期化します。

```python
spark.sql(f"CREATE TABLE {table} USING DELTA AS {seed}")
```

実行画面の `count` は行数、`total` は金額合計、`id1` は ID が1の行数です。

![a_init の実行出力。4行、金額合計1,000](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/04-a_init.png)

初期の金額合計は1,000です。更新では `id=1` の金額が100から150に変わり、`id=5` が加わります。

## 日付で置き換えるか、ID で置き換えるか

A は通常の `INSERT INTO` による追記です。KB の誤設定を再現したものではありません。

```python
# A
spark.sql(f"""INSERT INTO {table} {updates}""").collect()
```

![a1 の実行出力。6行、金額合計1,650](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/05-a1.png)

B と C はどちらも12月1日の既存行をすべて置き換えました。B は日付を明示し、C は更新データに含まれる日付を使います。

```python
# B
spark.sql(f"""INSERT INTO {table} REPLACE WHERE {predicate} {updates}""").collect()
```

![b1 の実行出力。4行、金額合計1,350](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/08-b1.png)

```python
# C
spark.sql(f"""INSERT INTO {table} REPLACE USING (business_date) {updates}""").collect()
```

![c1 の実行出力。4行、金額合計1,350](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/11-c1.png)

D と E は、入力と ID が一致した既存行を置き換えます。入力にない `id=2` の金額200が残るため、合計が日付単位より200多くなりました。

```python
# D
spark.sql(f"""INSERT INTO {table} REPLACE USING (id) {updates}""").collect()
```

![d1 の実行出力。5行、金額合計1,550](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/14-d1.png)

```python
# E
spark.sql(f"""INSERT INTO {table} AS t REPLACE ON t.id = s.id ({updates}) AS s""").collect()
```

![e1 の実行出力。5行、金額合計1,550](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/17-e1.png)

F は Knowledge Base の対処に沿って、PySpark の書き込み側に B と同じ条件を指定しました。

```python
(
    spark.sql(updates)
    .write.format("delta")
    .mode("overwrite")
    .option("replaceWhere", predicate)
    .saveAsTable(table)
)
```

![f1 の実行出力。4行、金額合計1,350](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/20-f1.png)

## 同じ2行を再送した場合と、0行だけを書いた場合

各方式で同じ2行を続けて2回書き込みました。空入力の列は、別の初期4行に `updates + " WHERE FALSE"` で作った0行を書き込んだ結果です。

![追記は再送後8行、日付置換は4行、ID 置換は5行。空入力で2行に減るのは B と F](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/02-results.png)

A の `id=1` は初回に2行、再送後に3行になりました。B～F は初回と再送後で、重複を含む全行が一致しました。

この結果が示す冪等性は、今回の入力に対する表の内容についてです。照合キーが NULL の行の再送や、入力自体に同じキーが複数ある場合の重複排除は検証していません。

## 範囲外の行を混ぜると、範囲内の更新も反映されない

![before の実行出力。4行、金額合計1,000](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/23-before.png)

B の更新に12月2日の1行を追加して、初期4行の表に書き込みました。

```python
bad = updates + " UNION ALL SELECT 6, DATE '2026-12-02', 600"
spark.sql(f"INSERT INTO {table} REPLACE WHERE {predicate} {bad}").collect()
```

![範囲外の12月2日を含む入力で制約違反](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/24-error.png)

![after の実行出力。4行、金額合計1,000](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/25-after.png)

`DELTA_REPLACE_WHERE_MISMATCH.INVARIANT_VIOLATION` が発生しました。エラー画面は先頭500文字の抜粋です。失敗前後で Delta のバージョンは0のまま、全4行の内容も合計1,000も変わりませんでした。今回は既定の制約チェックを使用しています。

## NULL 同士を同じキーとして扱うには

既存側と入力側に、同じ日付で `id` が NULL の行を1行ずつ用意しました。既存の金額は100、入力は150です。

```python
old_null = (
    "SELECT CAST(NULL AS INT) AS id, DATE '2026-12-01' AS business_date, 100 AS amount"
)
new_null = (
    "SELECT CAST(NULL AS INT) AS id, DATE '2026-12-01' AS business_date, 150 AS amount"
)
```

![using の実行出力。2行、金額合計250](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/26-using.png)

![eq の実行出力。2行、金額合計250](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/27-eq.png)

![safe の実行出力。1行、金額合計150](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/28-safe.png)

![通常の等価比較では2行で250、NULL 安全等価比較では1行で150](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/03-null.png)

`USING` と通常の `=` では NULL 同士が一致しないため、既存行が残ります。`<=>` は NULL 同士でも真になるため、既存行が150の行に置き換わります。

複合キーでは、既存側に12月3日の NULL 行（金額400）を加えて、12月1日の行だけを更新しました。次は実行した SQL の照合条件です。

```sql
REPLACE ON t.id <=> s.id AND t.business_date <=> s.business_date
```

![compound の実行出力。2行、金額合計550](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/29-compound.png)

12月1日の150と12月3日の400が残り、合計は550になりました。この2行を初期状態として、日付条件を外した場合との比較はしていません。

## 実行環境によって変わるパーティション要件

2027年1月1日に確認した AWS 版の公式資料によると、SQL の `REPLACE USING` は Databricks Runtime（DBR）16.3～17.1 ではパーティション表が必須で、全パーティション列を指定します。17.2 以降は非パーティション表や Liquid Clustering の表でも任意の列を使えます。

SQL の `REPLACE ON` は DBR 17.1 以降、`REPLACE WHERE` は 12.2 LTS 以降に対応します。Python・Scala の書き込み API は `replaceWhere` が 9.1 LTS 以降、`replaceUsing` と `replaceOn` が 18.2 以降です。

Databricks SQL 2026.32 のリリースノートにも USING と ON が掲載されています。2026年8月11日に Preview で提供され、8月24日に Current への展開が始まりました。今回試した Python の書き込み API は F の `replaceWhere` だけです。旧 DBR と SQL Warehouse での動作は今回の実測範囲外です。

## 日次処理では、0件の意味を先に決める

**日次全件置換**では、対象日を固定し、別日の混入も検出したい場合は `REPLACE WHERE` を使います。入力に含まれる日をまとめて入れ替えるなら `REPLACE USING (business_date)` が使えます。C では入力に登場しない12月2日と3日の旧行は残りました。B と C はいずれも各日の全件が揃っていることが前提です。

**差分更新**では、非 NULL の ID ごとに行全体を置き換えるなら `REPLACE USING (id)` を使います。NULL 同士も同じキーとみなして行を置き換えるなら、単一キーでも複合キーでも `REPLACE ON` と `<=>` を使います。D と E では入力にない ID が残るため、削除を反映するには別の処理が必要です。

**空入力**でも、対象日が本当に0件だと確認できた場合は B や F で旧データを消せます。C は0件では既存行を削除しません。未着や抽出失敗の可能性があるなら、上流の完了通知や件数を確認できるまで書き込みを止めます。

## 再送と空入力の実行記録

各方式の出力を A～F の順に示します。末尾が `2` のものは再送後、`_empty1` は初期4行に0件を書き込んだ直後です。

### A　追記

![a2 の実行出力。8行、金額合計2,300](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/06-a2.png)

![a_empty1 の実行出力。4行、金額合計1,000](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/07-a_empty1.png)

### B　WHERE で日付を固定

![b2 の実行出力。4行、金額合計1,350](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/09-b2.png)

![b_empty1 の実行出力。2行、金額合計700](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/10-b_empty1.png)

### C　USING で日付を照合

![c2 の実行出力。4行、金額合計1,350](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/12-c2.png)

![c_empty1 の実行出力。4行、金額合計1,000](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/13-c_empty1.png)

### D　USING で ID を照合

![d2 の実行出力。5行、金額合計1,550](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/15-d2.png)

![d_empty1 の実行出力。4行、金額合計1,000](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/16-d_empty1.png)

### E　ON で ID を照合

![e2 の実行出力。5行、金額合計1,550](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/18-e2.png)

![e_empty1 の実行出力。4行、金額合計1,000](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/19-e_empty1.png)

### F　DataFrameWriter で日付を固定

![f2 の実行出力。4行、金額合計1,350](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/21-f2.png)

![f_empty1 の実行出力。2行、金額合計700](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/419bd9720af033e03d0c0af38a3f329abcc2e6d8/articles/note/2026/202612/kb-delta-selective-overwrite/images/22-f_empty1.png)

## 参考資料

[Databricks Knowledge Base｜Auto Loader と replaceWhere による重複への対処](https://kb.databricks.com/en_US/delta-live-tables/handling-data-duplication-issues-with-databricks-autoloader-and-delta-lake-using-replacewhere)

[Selectively overwrite data with Delta Lake](https://docs.databricks.com/aws/en/delta/selective-overwrite)

[INSERT](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-dml-insert-into)

[Databricks SQL 2026 リリースノート](https://docs.databricks.com/aws/en/sql/release-notes/2026)

#Databricks #DeltaLake #SQL #PySpark #データエンジニアリング
