# Databricks notebook source
# 書き込み可能な専用スキーマで実行。各巡で新規の検証用テーブルを作成し、削除せず保持する。
from time import perf_counter_ns
from uuid import uuid4


def measure(mode, size):
    source = f"(SELECT id DIV 100 AS customer_id, id DIV 20 AS order_id, id+1 AS amount FROM {table} WHERE id < {size})"
    lines = f"SELECT amount FROM {source} d"
    if mode == "agg":
        sql = f"SELECT count(*) AS n, sum(amount) AS total FROM {source} d"
    elif mode == "python":
        sql = lines
    else:
        action = {
            "minimal": "ITERATE scan_rows;",
            "one": "SET total = total + item.amount;",
            "two": "SET n = n + 1, total = total + item.amount;",
            "select": "SELECT item.amount AS observed;",
        }[mode]
        label = "scan_rows: " if mode == "minimal" else ""
        final = "" if mode == "select" else "SELECT n, total;"
        sql = f"""BEGIN
    DECLARE n BIGINT DEFAULT 0;
    DECLARE total BIGINT DEFAULT 0;
    {label}FOR item AS {lines} DO
        {action}
    END FOR;
    {final}
END"""
    start = perf_counter_ns()
    rows = spark.sql(sql).collect()
    fetched = perf_counter_ns()
    if mode == "python":
        n = total = 0
        for row in rows:
            n += 1
            total += row[0]
        stop = perf_counter_ns()
        answer = [n, total]
    else:
        stop = fetched
        answer = list(rows[0])
    return [
        mode,
        size,
        (stop - start) / 1e6,
        (fetched - start) / 1e6,
        (stop - fetched) / 1e6,
        len(rows),
        answer,
    ]


def run_round(round_id):
    global table
    modes = ["agg", "minimal", "one", "two", "select", "python"]
    shift = (round_id - 1) * 2
    order = modes[shift:] + modes[:shift]
    table = "bench_six_" + uuid4().hex
    print(table)
    spark.sql(f"CREATE TABLE {table} USING DELTA AS SELECT id FROM range(1000)")
    print(spark.sql(f"SELECT count(*), sum(id+1) FROM {table}").collect())
    records = []
    for size in [5, 1000]:
        for mode in order:
            record = measure(mode, size)
            print(round_id, record)
            records.append(record)
    return records


# COMMAND ----------

round_1 = run_round(1)

# COMMAND ----------

round_2 = run_round(2)

# COMMAND ----------

round_3 = run_round(3)
