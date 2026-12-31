# Databricks の Python セル内で、このファイル全体を一度に実行してください。
# 自分専用の未使用カタログ名を使い、検証中に他の利用者が書き込まないようにします。

# 実行環境と検証専用の名前を確認する
ns = "demo_cdf_stream"
schema = ns + ".cdf_demo"
table = schema + ".events"
out = {"runtime": spark.sql("SELECT current_version().dbr_version").first()[0]}
print(out)
# 専用カタログを新規作成する。既存なら例外で停止
spark.sql(f"CREATE CATALOG {ns}")
try:
    # 検証用スキーマを新規作成する
    spark.sql(f"CREATE SCHEMA {schema}")

    # 合成イベント用の空テーブルを作成する
    spark.sql(f"""CREATE TABLE {table} (id INT, amount INT)
            USING DELTA TBLPROPERTIES ('delta.enableRowTracking'='true', 'delta.enableChangeDataFeed'='false')""")

    # テーブルプロパティで方式を確認する
    out["properties"] = {
        r.key: r.value
        for r in spark.sql(f"SHOW TBLPROPERTIES {table}").collect()
        if r.key in ("delta.enableRowTracking", "delta.enableChangeDataFeed")
    }
    print(out["properties"])

    # 専用の空の管理ボリュームを作成する
    spark.sql(f"CREATE VOLUME {schema}.stream_checks")
    catalog = spark.sql("SELECT current_catalog()").first()[0]
    qualified = schema if "." in schema else catalog + "." + schema
    volume = "/Volumes/" + qualified.replace(".", "/") + "/stream_checks"
    checkpoint = volume + "/checkpoint"
    sink = schema + ".observed"

    # バッチ別のイベントを保存する空テーブルを作成する
    spark.sql(
        f"CREATE TABLE {sink} (batch_id BIGINT, ver BIGINT, id INT, kind STRING) USING DELTA"
    )

    # 6件を1コミットで追記し、履歴と入力ファイル数を確認する
    (
        spark.range(1, 7)
        .selectExpr("CAST(id AS INT) AS id", "CAST(id * 100 AS INT) AS amount")
        .write.format("delta")
        .mode("append")
        .option("maxRecordsPerFile", 2)
        .saveAsTable(table)
    )
    h = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first()
    out["initial_files"] = [
        h.version,
        h.operation,
        h.operationMetrics.get("numFiles"),
        spark.sql(
            f"SELECT count(DISTINCT _metadata.file_path) FROM {table} WHERE id BETWEEN 1 AND 6"
        ).first()[0],
    ]
    print(out["initial_files"])

    # 同じチェックポイントを使い、取得可能な変更を読み切る
    stream = (
        spark.readStream.format("delta")
        .option("readChangeFeed", "true")
        .option("maxFilesPerTrigger", 1)
        .table(table)
        .selectExpr(
            "streaming_batch_id() AS batch_id",
            "_commit_version AS ver",
            "id",
            "_change_type AS kind",
        )
    )
    q = (
        stream.writeStream.format("delta")
        .outputMode("append")
        .option("checkpointLocation", checkpoint)
        .trigger(availableNow=True)
        .toTable(sink)
    )
    q.awaitTermination()
    out["initial_batches"] = [
        list(r)
        for r in spark.sql(f"""
            SELECT batch_id, ver, kind, count(*), sort_array(collect_list(id))
            FROM {sink}
            GROUP BY batch_id, ver, kind ORDER BY batch_id, ver
        """).collect()
    ]
    print(out["initial_batches"])

    # 6件を1コミットで追記し、履歴と入力ファイル数を確認する
    (
        spark.range(7, 13)
        .selectExpr("CAST(id AS INT) AS id", "CAST(id * 100 AS INT) AS amount")
        .write.format("delta")
        .mode("append")
        .option("maxRecordsPerFile", 2)
        .saveAsTable(table)
    )
    h = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first()
    out["next_files"] = [
        h.version,
        h.operation,
        h.operationMetrics.get("numFiles"),
        spark.sql(
            f"SELECT count(DISTINCT _metadata.file_path) FROM {table} WHERE id BETWEEN 7 AND 12"
        ).first()[0],
    ]
    print(out["next_files"])

    # 同じチェックポイントを使い、取得可能な変更を読み切る
    stream = (
        spark.readStream.format("delta")
        .option("readChangeFeed", "true")
        .option("maxFilesPerTrigger", 1)
        .table(table)
        .selectExpr(
            "streaming_batch_id() AS batch_id",
            "_commit_version AS ver",
            "id",
            "_change_type AS kind",
        )
    )
    q = (
        stream.writeStream.format("delta")
        .outputMode("append")
        .option("checkpointLocation", checkpoint)
        .trigger(availableNow=True)
        .toTable(sink)
    )
    q.awaitTermination()
    out["next_batches"] = [
        list(r)
        for r in spark.sql(f"""
            SELECT batch_id, ver, kind, count(*), sort_array(collect_list(id))
            FROM {sink}
            GROUP BY batch_id, ver, kind ORDER BY batch_id, ver
        """).collect()
    ]
    print(out["next_batches"])

    # チェックポイントのみを削除してボリュームを確認する
    out["checkpoint_removed"] = dbutils.fs.rm(checkpoint, True)
    out["checkpoint_remaining"] = len(dbutils.fs.ls(volume))
    print(out["checkpoint_removed"], out["checkpoint_remaining"])

    # 検証用のボリュームを削除し、残存数を確認する
    spark.sql(f"DROP VOLUME {schema}.stream_checks")
    out["volumes_remaining"] = spark.sql(f"SHOW VOLUMES IN {schema}").count()
    print(out["volumes_remaining"])

    # 検証用の出力テーブルを削除して残存を確認する
    spark.sql(f"DROP TABLE {sink}")
    out["sink_exists"] = spark.catalog.tableExists(sink)
    print(out["sink_exists"])

    # テーブルを削除し、残存の有無を確認する
    spark.sql(f"DROP TABLE {table}")
    out["table_exists"] = spark.catalog.tableExists(table)
    print(out["table_exists"])
finally:
    # 今回作成した専用領域を削除し、同名の残存数を表示する
    spark.sql(f"DROP CATALOG {ns} CASCADE")
    out["namespace_remaining"] = spark.sql(f"SHOW CATALOGS LIKE '{ns}'").count()
    print(out["namespace_remaining"])
