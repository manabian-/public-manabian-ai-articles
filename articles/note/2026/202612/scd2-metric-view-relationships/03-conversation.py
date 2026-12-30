"""既存の検証用Spaceで02-genie.sqlの各質問を新しい会話に送る例。SQL実行費用が発生します。"""
import json
import os
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

host = os.environ["DATABRICKS_HOST"].rstrip("/")
if not host.startswith("https://"):
    raise ValueError("HTTPS のワークスペース URL を設定してください")


def request(path, body=None):
    req = Request(
        host + "/api/2.0/genie/spaces/" + path,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": "Bearer " + os.environ["DATABRICKS_TOKEN"],
            "Content-Type": "application/json",
        },
    )
    with urlopen(req, timeout=90) as response:
        return json.load(response)


source = Path(__file__).with_name("02-genie.sql").read_text(encoding="utf-8")
for number, side, question in re.findall(r"^-- (\d+b?) (east|west) (.+)$", source, re.M):
    space = os.environ["GENIE_SPACE_" + side.upper()]
    message = request(space + "/start-conversation", {"content": question})
    path = f"{space}/conversations/{message['conversation_id']}/messages/{message['message_id']}"
    for _ in range(60):
        time.sleep(3)
        result = request(path)
        if result["status"] in {"COMPLETED", "FAILED", "CANCELLED", "EXPIRED"}:
            break
    print(number, side, question, result["status"])
    for attachment in result.get("attachments", []):
        if "query" in attachment:
            print(attachment["query"]["query"])
            if result["status"] == "COMPLETED":
                data = request(path + "/attachments/" + attachment["attachment_id"] + "/query-result")
                print(data["statement_response"]["result"]["data_array"])
