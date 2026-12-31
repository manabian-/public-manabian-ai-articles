# 専用のNotebookセッション限定。共有セッションでは実行しない。
original = spark.conf.get("spark.sql.ansi.enabled")
try:
    spark.conf.set("spark.sql.ansi.enabled", "false")
    sql = "SELECT CAST('ABC' AS INT), 200 / 0, CAST(2147483647 AS INT) + 1"
    print(list(spark.sql(sql).first()))
finally:
    spark.conf.set("spark.sql.ansi.enabled", original)
    print("restored", spark.conf.get("spark.sql.ansi.enabled"))
