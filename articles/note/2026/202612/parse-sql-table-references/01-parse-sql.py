# Databricks の Python ノートブックで実行する。
import json
import re

for row in spark.sql("DESCRIBE FUNCTION EXTENDED parse_sql").collect():
    print(row[0])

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

# 対照の単純な正規表現は当初の7文に適用した。
for key in "ABCDEFG":
    print(key, re.findall(r"\b(?:FROM|JOIN)\s+([\w.]+)", queries[key], re.I))
