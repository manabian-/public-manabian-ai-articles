"""Python 3.10+。自分のワークスペースに対してのみ使用。"""

import json
import os
import re
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def request(method, path, data, timeout):
    host = os.environ["DATABRICKS_HOST"].rstrip("/")
    target = urlsplit(host)
    if (
        target.scheme != "https"
        or not target.hostname
        or target.username
        or target.path
        or target.query
        or target.fragment
    ):
        raise ValueError("HTTPSのワークスペースのオリジンを指定してください")
    req = Request(
        host + "/api/2.0/sql/statements" + path,
        method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["DATABRICKS_API_TOKEN"],
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=timeout) as res:
            raw = res.read()
            if not raw and path.endswith("/cancel"):
                return res.status, {}
            return res.status, json.loads(raw)
    except HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}") from None
    except (URLError, ValueError) as e:
        raise RuntimeError("通信または応答形式のエラー") from None


def execute(sql, warehouse, options=None, budget=60):
    start = time.monotonic()
    deadline = start + budget
    states = []
    path = ""
    delay = 1
    payload = dict(
        options or {},
        statement=sql,
        warehouse_id=warehouse,
        disposition="INLINE",
        format="JSON_ARRAY",
    )
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("待機上限")
            code, r = request(
                "GET" if path else "POST", path, None if path else payload, left
            )
            if not path:
                first = code
                path = "/" + r["statement_id"]
            status = r["status"]
            state = status["state"]
            states.append(state)
            if state in ("SUCCEEDED", "FAILED", "CANCELED", "CLOSED"):
                break
            if state not in ("PENDING", "RUNNING"):
                raise RuntimeError("未知の状態")
            if time.monotonic() + delay >= deadline:
                raise TimeoutError("次の取得前に待機上限")
            time.sleep(delay)
            delay = min(delay * 2, 5)
    except Exception as original:
        if path and states and states[-1] in ("PENDING", "RUNNING"):
            try:
                request("POST", path + "/cancel", {}, 5)
            except Exception as cancel_error:
                raise original from cancel_error
        raise
    error = status.get("error", {})
    msg = error.get("message", "")
    cls = re.search(r"\[([A-Z_.0-9]+)\]", msg)
    sqlstate = re.search(r"SQLSTATE:?\s*([A-Z0-9]{5})", msg)
    rows = None
    if state == "SUCCEEDED":
        m = r["manifest"]
        rows = r.get("result", {}).get("data_array") or []
        if (
            m.get("truncated")
            or m["total_row_count"] != len(rows)
            or m.get("total_chunk_count", 0) > 1
        ):
            raise ValueError("結果が不完全です。小規模な単一チャンク専用です")
    return dict(
        http=first,
        states=states,
        polls=len(states) - 1,
        final=state,
        rows=rows,
        elapsed_s=round(time.monotonic() - start, 3),
        error_class=cls[1] if cls else None,
        sqlstate=sqlstate[1] if sqlstate else None,
        api_error=error.get("error_code"),
    )


aggregate = "SELECT COUNT(*) AS row_count, SUM(id) AS total, MIN(id) AS min_id, MAX(id) AS max_id FROM range(100)"
cases = {
    "a_default": (aggregate, {}),
    "b_async": (aggregate, {"wait_timeout": "0s"}),
    "c_continue": (aggregate, {"wait_timeout": "5s", "on_wait_timeout": "CONTINUE"}),
    "d_parameter": (
        "SELECT COUNT(*) AS cnt, SUM(id) AS total FROM range(100) WHERE id < :limit_value",
        {"parameters": [{"name": "limit_value", "type": "INT", "value": "10"}]},
    ),
    "e_invalid": ("SELEC 1", {}),
    "f_empty": ("SELECT id FROM range(100) WHERE id < 0", {}),
}
if __name__ == "__main__":
    warehouse = os.environ["DATABRICKS_WAREHOUSE_ID"]
    for test_name, (sql, options) in cases.items():
        print(
            json.dumps(dict(test_name=test_name, **execute(sql, warehouse, options))),
            flush=True,
        )
