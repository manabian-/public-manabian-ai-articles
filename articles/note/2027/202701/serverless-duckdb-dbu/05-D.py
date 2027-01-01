# Databricks notebook source
from time import perf_counter, time_ns

started = time_ns()
t0 = perf_counter()
import json
import os

first_ms = (perf_counter() - t0) * 1000
print("first cell", started, first_ms)

# COMMAND ----------

result = {
    "start_ns": started,
    "pid": os.getpid(),
    "first_python_ms": first_ms,
}
times = []
values = []
for i in range(3):
    begin = perf_counter()
    value = spark.sql(
        "SELECT sum(id) FROM demo_dbu_compare.bench.probe"
    ).collect()[0][0]
    times.append(round((perf_counter() - begin) * 1000, 3))
    values.append(int(value))
result.update(
    ms=times, values=values, elapsed_ms=round((perf_counter() - t0) * 1000, 3)
)
assert values == [499999500000] * 3
dbutils.notebook.exit(json.dumps(result))
