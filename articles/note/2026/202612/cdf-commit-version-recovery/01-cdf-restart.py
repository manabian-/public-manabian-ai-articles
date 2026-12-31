# Databricks の Python セル内で、このファイル全体を一度に実行してください。
# 自分専用の未使用カタログ名を使い、検証中に他の利用者が書き込まないようにします。

# 実行環境と検証専用の名前を確認する
ns = "demo_cdf_restart"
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

    # V1 の変更を1文で記録し、履歴から実バージョンを読む
    spark.sql(f"INSERT INTO {table} VALUES (1,100), (2,200), (3,300)")
    h = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first()
    v1 = h.version
    out["V1"] = [v1, h.operation]
    print(out["V1"])

    # V2 の変更を1文で記録し、履歴から実バージョンを読む
    spark.sql(f"UPDATE {table} SET amount = amount + 10 WHERE id IN (1,2)")
    h = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first()
    v2 = h.version
    out["V2"] = [v2, h.operation]
    print(out["V2"])

    # V3 の変更を1文で記録し、履歴から実バージョンを読む
    spark.sql(f"DELETE FROM {table} WHERE id = 3")
    h = spark.sql(f"DESCRIBE HISTORY {table} LIMIT 1").first()
    v3 = h.version
    out["V3"] = [v3, h.operation]
    print(out["V3"])

    # 最終状態と合計を確認する
    out["final"] = [
        list(r)
        for r in spark.sql(
            f"SELECT id, amount, sum(amount) OVER () AS total FROM {table} ORDER BY id"
        ).collect()
    ]
    print(out["final"])

    # 開始・終了を変えてイベント列を比較する
    for tag, lo, hi in [("all", v1, v3), ("v2_only", v2, v2), ("v2_to_v3", v2, v3)]:
        out[tag] = [
            list(r)
            for r in spark.sql(f"""
                SELECT _commit_version, id, _change_type, amount
                FROM table_changes('{table}', {lo}, {hi})
                ORDER BY _commit_version, id, _change_type
            """).collect()
        ]
        print(tag, len(out[tag]), out[tag])

    # 全件反映時と1件だけの部分反映時に同じ上限値から再開する
    events = out["all"]
    first = [r for r in events if r[0] == v1]
    partial = [r for r in first if r[1] == 1]
    for tag, applied in [("complete", first), ("partial", partial)]:
        last = max(r[0] for r in applied)
        later = [r for r in events if r[0] > last]
        got = applied + later
        out[tag] = {
            "last": last,
            "later": len(later),
            "received": len(got),
            "missing": [r for r in events if r not in got],
        }
        print(tag, out[tag])

    # 開始点を含めて読み直し、合成データのキーで重複を取り除く
    replay = partial + [r for r in events if r[0] >= last]
    dedup = {tuple(r[:3]): r for r in replay}
    out["replay"] = replay
    out["dedup"] = sorted(dedup.values())
    print(len(replay), replay, len(dedup), out["dedup"])

    # テーブルを削除し、残存の有無を確認する
    spark.sql(f"DROP TABLE {table}")
    out["table_exists"] = spark.catalog.tableExists(table)
    print(out["table_exists"])
finally:
    # 今回作成した専用領域を削除し、同名の残存数を表示する
    spark.sql(f"DROP CATALOG {ns} CASCADE")
    out["namespace_remaining"] = spark.sql(f"SHOW CATALOGS LIKE '{ns}'").count()
    print(out["namespace_remaining"])
