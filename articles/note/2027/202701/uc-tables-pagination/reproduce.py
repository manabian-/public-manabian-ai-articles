import os
from importlib.metadata import version
from time import sleep

import requests
from databricks.sdk import WorkspaceClient

host = os.environ["DATABRICKS_HOST"].rstrip("/")
access = os.environ["DATABRICKS_TOKEN"]
w = WorkspaceClient(host=host, token=access, auth_type="pat")
http = requests.Session()
http.headers["Authorization"] = f"Bearer {access}"
catalog = "demo_uc_pages_05"
schema = "sample"
scope = dict(catalog_name=catalog, schema_name=schema)
url = host + "/api/2.1/unity-catalog/tables"


def sql(statement):
    api = w.statement_execution
    r = api.execute_statement(statement, warehouse, wait_timeout="30s")
    while r.status.state.value in ("PENDING", "RUNNING"):
        sleep(1)
        r = api.get_statement(r.statement_id)
    if r.status.state.value != "SUCCEEDED":
        raise RuntimeError(r.status.error.error_code)
    return r.result.data_array or []


def scan(limit, once=False):
    params = dict(scope, max_results=limit)
    names = []
    while True:
        response = http.get(url, params=params, timeout=30)
        page = response.json()
        if not response.ok:
            print(limit, response.status_code, page.get("error_code"))
            return
        batch = [t["name"] for t in page.get("tables", [])]
        names.extend(batch)
        print(
            limit, response.status_code, len(batch), bool(page.get("next_page_token"))
        )
        if once or not page.get("next_page_token"):
            return names
        params["page_token"] = page["next_page_token"]


def run():
    global warehouse
    warehouse = next(x.id for x in w.warehouses.list() if x.enable_serverless_compute)
    print(version("databricks-sdk"), sql("SELECT current_version().dbsql_version"))
    exists = f"SHOW CATALOGS LIKE '{catalog}'"
    if sql(exists):
        raise RuntimeError("occupied")
    sql(f"CREATE CATALOG {catalog}")
    try:
        prefix = f"{catalog}.{schema}"
        sql(f"CREATE SCHEMA {prefix}")
        for i in range(1, 6):
            sql(f"CREATE TABLE {prefix}.t{i:02} USING DELTA AS SELECT {i} AS id")
        print("show", sorted(r[1] for r in sql(f"SHOW TABLES IN {prefix}")))
        print("once", sorted(scan(2, once=True)))
        for limit in [0, 1, 2]:
            print("all", limit, sorted(scan(limit)))
            print(
                "sdk",
                limit,
                sorted(t.name for t in w.tables.list(**scope, max_results=limit)),
            )
        print("negative", scan(-1))
    finally:
        sql(f"DROP CATALOG {catalog} CASCADE")
        print("remaining", len(sql(exists)))


if __name__ == "__main__":
    run()
