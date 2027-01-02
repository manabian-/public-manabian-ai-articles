"""Databricks Apps entry point. One process owns one JVM."""

import os, threading, json, asyncio, time
from urllib.parse import urlsplit
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from databricks.sdk.core import Config
from engine import Engine, Invalid, start, checked

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
engine = Engine()
gate = threading.Lock()
cfg = None


def run(query, mode):
    global cfg
    try:
        start()
        text = checked(query)
        if cfg is None:
            cfg = Config()
        token = cfg.authenticate()["Authorization"].split(" ", 1)[1]
        engine.connect(urlsplit(cfg.host).hostname, token)
        return engine.query(text, mode == "sql")
    except Invalid:
        raise
    except Exception as exc:
        print("Ontop failure", type(exc).__name__, flush=True)
        engine.close()
        raise
    finally:
        gate.release()


@app.get("/")
def home():
    return FileResponse(
        "index.html",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; object-src 'none'; base-uri 'none'",
        },
    )


@app.post("/api/query")
async def query(request: Request):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "JSON が必要です。")
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 16384:
            raise HTTPException(413, "入力が長すぎます。")
    try:
        data = json.loads(raw)
        if (
            not isinstance(data, dict)
            or data.get("mode") not in ("sql", "run")
            or not isinstance(data.get("query"), str)
        ):
            raise ValueError
    except (ValueError, RecursionError):
        raise HTTPException(400, "入力を確認してください。") from None
    if not gate.acquire(False):
        raise HTTPException(429, "処理中です。しばらくしてから再実行してください。")
    begin = time.monotonic()
    try:
        task = asyncio.get_running_loop().run_in_executor(
            None, run, data["query"], data["mode"]
        )
        result = await asyncio.wait_for(asyncio.shield(task), 110)
    except Invalid as err:
        raise HTTPException(400, str(err)) from None
    except TimeoutError:
        raise HTTPException(
            504,
            "応答待ちがタイムアウトしました。処理が終了するまで次の実行をお待ちください。",
        ) from None
    except Exception:
        raise HTTPException(
            502,
            "Ontop で処理できませんでした。構文または Warehouse の状態を確認してください。",
        ) from None
    result["ms"] = round((time.monotonic() - begin) * 1000)
    response = JSONResponse(result, headers={"Cache-Control": "no-store"})
    if len(response.body) > 2000000:
        raise HTTPException(413, "出力が大きすぎます。条件を追加してください。")
    return response


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("DATABRICKS_APP_PORT", "8000")),
        access_log=False,
    )
