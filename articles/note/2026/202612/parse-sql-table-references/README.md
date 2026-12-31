# Databricks の parse_sql で SQL を実行せずに参照テーブルを抽出できるか

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Databricks の `parse_sql` による SQL の構文解析と参照テーブル名の抽出の検証記事です。

[Databricks Runtime 19 リリースノート（parse_sql）](https://docs.databricks.com/aws/en/release-notes/runtime/19)

## この記事の全体像

BI の SQL を移行するとき、クエリを動かさずに読み取り先を一覧にできるでしょうか。今回の単純な SELECT と JOIN では、`parse_sql` が参照名を抽出し、CTE の別名やメモに書いたテーブル名を除外しました。ただし、入力を途中で切った `SELECT * FROM` も解析に成功したため、参照先が空の文には確認が必要です。

![CTE の x と文字列内の demo.fake を拾う正規表現と、demo.orders だけを返す parse_sql](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/c8605642fb8a76d1c6e254cc52fbeddeb34c58cc/articles/note/2026/202612/parse-sql-table-references/images/01-overview.png)

CTE を含む D と、文字列を含む E のどちらでも、参照先の候補は `demo.orders` だけです。

## FROM が2回あっても、読み取り先は1つ

次の SQL で、最初の `FROM` はメモの一部です。

```sql
SELECT 'FROM demo.fake' AS memo FROM demo.orders
```

`FROM` または `JOIN` の後ろを機械的に抜き出すと、`demo.fake` まで棚卸しの対象になります。これに対し、`parse_sql` の戻り値のうち、読み取り先を表す部分は次のとおりでした。

```json
{"source_table_references": [["demo", "orders"]]}
```

関数が返したのは JSON 形式の文字列です。外側は文ごとの配列で、各文に参照名があれば、その配列が入ります。ここでは識別子の区切りを保つため、名前をピリオドでつなぐ前の配列で比較しました。

## 合成 SQL を解析する

生成AIが2026年12月31日、AWS 上の Databricks Serverless Jobs で検証しました。`current_version()` の DBR は 19.19.x、Spark は 4.2.0 です。既存の実行権限で組み込み関数を呼び出し、テーブルの作成・読み取りや設定変更は行っていません。最小権限の切り分けは未実施です。

AWS 向け Runtime 19 のリリースノートでは、2026年9月1日の追加項目にこの関数が載っています。関数単体の提供段階は確認できませんでした。引数と戻り値は、実行先で次のコマンドを使って確認しました。

```sql
DESCRIBE FUNCTION EXTENDED parse_sql
```

表示された構文は `parse_sql(sqlStmt[, mode])` で、既定のモードは `PARSE` です。以下は実測した処理を、Databricks の Python ノートブックで繰り返せるようにまとめたものです。実行するのは関数を呼ぶ外側の SELECT だけで、調べたい SQL は `:q` に文字列として渡します。

```python
import json

# SQL の例はすべて文字列。対象文を直接 spark.sql に渡さない。
queries = {
    "A": "SELECT 1",
    "B": "SELECT id FROM demo.orders",
    "C": "SELECT o.id,c.name FROM demo.orders o JOIN demo.customers c ON o.cid=c.id",
    "D": "WITH x AS (SELECT id FROM demo.orders) SELECT * FROM x",
    "E": "SELECT 'FROM demo.fake' AS memo FROM demo.orders",
    "F": "SELECT * FROM",
    "G": "SELECT * FROM demo.not_existing_table",
    "H": "SELECT * FROM (",
}

# 解析と抽出を分ける。既定の PARSE モードでのみ検証する。
observations = {}
for key, sql in queries.items():
    raw = spark.sql("SELECT parse_sql(:q)", args={"q": sql}).first()[0]
    observations[key] = raw
    # 合成データ専用。実際の SQL の解析結果は出力しない。
    print(key, raw)

# 各入力が単一の文である場合に限る。失敗は空配列と区別する。
extracted = {}
for key in queries:
    (statement,) = json.loads(observations[key])
    if statement["parse_success"]:
        extracted[key] = statement.get("source_table_references", [])
    else:
        extracted[key] = {"error": statement["error"].get("errorClass")}
print(extracted)
```

## 正解集合との比較

![A〜H の期待件数と抽出結果。A〜EとGは一致し、Fは失敗予想に反して成功・0件。Hは失敗。正規表現はDとEで各1件過剰](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/c8605642fb8a76d1c6e254cc52fbeddeb34c58cc/articles/note/2026/202612/parse-sql-table-references/images/02-results.png)

この例は入力ごとに解析結果が1文分であることを前提にしています。結果が0件または複数件なら Python のアンパックで ValueError が発生し、その先の抽出も止まります。

正規表現は A〜G に適用し、H は構文エラーを確認するために追加しました。

期待した参照名は A が空、B・D・E が demo.orders、C が demo.orders と demo.customers、G が demo.not_existing_table です。A〜E と G の6文では、あらかじめ決めた参照名の集合に対する過剰検出も取りこぼしもありませんでした。D の `x` は WITH 句の中で定義した一時的な名前です。関数の生の結果にすでに含まれていなかったので、Python で CTE 名を除外する処理は加えていません。

比較用の正規表現は次の1行です。D では `x`、E では `demo.fake` がそれぞれ余分に入りました。これは、この単純なパターンに限った比較です。

```python
import re

print(re.findall(r"\b(?:FROM|JOIN)\s+([\w.]+)", queries["E"], re.I))
```

## 参照が空でも、確認を省けない理由

F の `SELECT * FROM` には構文エラーを期待していました。実際は `parse_success` が true で、`source_table_references` は省略されていました。さらに `select_list` には次の名前が残りました。

```json
{"select_list": [{"name": ["FROM"]}]}
```

A の `SELECT 1` と F は、抽出後の配列だけ見ると同じ `[]` です。また、将来 JSON のキー名が変わった場合も、このコードは空配列を補う可能性があります。元の文を残していないと、抽出結果から SQL の欠落を判断できません。

そこで H として開き括弧を1つ加えた `SELECT * FROM (` を試すと、今度は `parse_success` が false になり、JSON 内に `PARSE_SYNTAX_ERROR` が返りました。外側の SELECT は正常に終了しました。

追試で `SELECT * FROM demo.orders JOIN` と `SELECT * FROM demo.orders o JOIN` を同じ方法で渡すと、どちらも `PARSE_SYNTAX_ERROR` でした。F の結果をほかの途切れ方には一般化できません。

G の `demo.not_existing_table` も名前として返りました。実機の関数説明によると、既定の PARSE は名前解決を行いません。この名前は存在しない想定で用意し、今回の検証でもカタログへの実在確認は行っていません。既定のモードで取得した名前から、実際に読み取れるか、テーブルかビューか、ビューの先に何があるかは分かりません。

## 移行前の棚卸しで使うなら

棚卸しでは、次の二段階に分けるとよさそうです。まず、原文を参照できる管理番号、解析の成否、読み取り先の候補を一緒に残します。次に、解析エラーと参照候補ゼロの文を別々に確認し、候補の実在と依存関係を権限のある環境で確かめます。参照が1件以上あっても、文全体を取得できた保証はありません。取得元との文字数照合も必要です。

掲載コードの生 JSON 出力は合成データの確認用です。H のエラーには入力文が含まれました。実際の棚卸しでは SQL や生のエラーをログに出さず、原文へのアクセスも制限します。

実機の関数説明では JSON の形式が変わり得るとされています。更新後は B のような参照が必ずある文でキーを確認してください。キー名の変更を見落とすと、上のコードでは参照がすべて空でも気付けません。

同じ説明にある `ANALYZE` モードは今回試していません。解析時にファイルのスキーマ推論などが起こり得るため、文字列だけを扱いたい場合には注意が必要です。サブクエリ、入れ子の CTE、3階層名、更新文、複数文の一括入力、動的 SQL、他社方言も検証の範囲外です。

着想を得た Genie Migrate Assessment の発表では、移行対象の依存関係の可視化を扱っています。この検証から同製品の内部実装や、完全なデータリネージの取得可否までは判断できません。

## 参考資料

[Databricks Runtime 19（2026年9月1日の機能追加、12月23日更新）](https://docs.databricks.com/aws/en/release-notes/runtime/19)

[Serverless compute リリースノート（2026年8月31日の項目）](https://docs.databricks.com/aws/en/release-notes/serverless)

[DESCRIBE FUNCTION](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-syntax-aux-describe-function)

[Parameter markers](https://docs.databricks.com/aws/en/sql/language-manual/sql-ref-parameter-marker)

[Genie Migrate Assessment の一般提供発表（2026年12月29日公開）](https://www.databricks.com/blog/confidently-plan-your-migration-databricks-lakehouse-genie-migrate-assessment-now-generally)

#Databricks #SQL #データ移行 #データリネージ #構文解析
