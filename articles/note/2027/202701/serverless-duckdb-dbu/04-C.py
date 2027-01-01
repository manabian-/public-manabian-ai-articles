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
import re
import certifi
import tempfile
from databricks.sdk import WorkspaceClient


def attach(con, catalog):
    client = WorkspaceClient()
    host = client.config.host.rstrip("/")
    if not re.fullmatch(
        r"https://adb-[0-9]+[.][0-9]+[.]azuredatabricks[.]net", host
    ):
        raise ValueError("Unexpected workspace")
    header = client.config.authenticate()["Authorization"]
    if not header.startswith("Bearer "):
        raise ValueError("Bearer required")
    try:
        con.execute(
            "CREATE TEMPORARY SECRET uc_token (TYPE iceberg, TOKEN '"
            + header[7:].replace("'", "''")
            + "')"
        )
    except Exception:
        raise RuntimeError("Secret creation failed") from None
    endpoint = host + "/api/2.1/unity-catalog/iceberg-rest"
    con.execute(
        f"ATTACH '{catalog}' AS uc (TYPE iceberg, SECRET uc_token, URI '{endpoint}', ACCESS_DELEGATION_MODE 'vended_credentials', READ_ONLY)"
    )


folder = tempfile.TemporaryDirectory()
os.environ["SSL_CERT_FILE"] = certifi.where()
con = duckdb.connect(
    config={"extension_directory": folder.name, "threads": 2}
)
for ext in ("httpfs", "azure", "iceberg"):
    con.execute("INSTALL " + ext)
    con.execute("LOAD " + ext)
con.execute("SET azure_transport_option_type='curl'")
attach(con, "demo_dbu_compare")
result = {
    "start_ns": started,
    "pid": os.getpid(),
    "first_python_ms": first_ms,
}
times = []
values = []
for i in range(3):
    begin = perf_counter()
    value = con.execute("SELECT sum(id) FROM uc.bench.probe").fetchone()[0]
    times.append(round((perf_counter() - begin) * 1000, 3))
    values.append(int(value))
result.update(
    ms=times, values=values, elapsed_ms=round((perf_counter() - t0) * 1000, 3)
)
assert values == [499999500000] * 3
con.close()
folder.cleanup()
dbutils.notebook.exit(json.dumps(result))
