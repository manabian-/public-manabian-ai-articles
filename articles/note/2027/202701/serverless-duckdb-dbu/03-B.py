# Databricks notebook source
from time import perf_counter, time_ns

started = time_ns()
t0 = perf_counter()
import json
import os

first_ms = (perf_counter() - t0) * 1000
print("first cell", started, first_ms)

# COMMAND ----------

# MAGIC %pip install duckdb==2.0.1

# COMMAND ----------

import duckdb

con = duckdb.connect(config={"threads": 2})
result = {
    "start_ns": started,
    "pid": os.getpid(),
    "first_python_ms": first_ms,
}
times = []
values = []
for i in range(3):
    begin = perf_counter()
    value = con.execute(
        "SELECT sum(id) FROM range(1000000) t(id)"
    ).fetchone()[0]
    times.append(round((perf_counter() - begin) * 1000, 3))
    values.append(int(value))
result.update(
    ms=times, values=values, elapsed_ms=round((perf_counter() - t0) * 1000, 3)
)
assert values == [499999500000] * 3
con.close()
dbutils.notebook.exit(json.dumps(result))
