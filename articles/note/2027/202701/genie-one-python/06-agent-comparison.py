"""専用の Genie Agent を新規作成し、固定の質問を計6回送る。既存 Agent は変更しない。"""

import json
import os
import subprocess
import uuid

namespace = "demo.sales"
question = "各 id と amount と顧客ランクを id 昇順で一覧表示してください"
function = namespace + ".customer_rank"


def cli(*args):
    return json.loads(subprocess.check_output(["databricks", *args, "-o", "json"]))


definition = {
    "version": 2,
    "data_sources": {"tables": [{"identifier": namespace + ".purchases"}]},
    "instructions": {
        "sql_functions": [{"id": uuid.uuid4().hex, "identifier": function}]
    },
}
settings = {
    "title": "Customer rank test " + uuid.uuid4().hex[:8],
    "warehouse_id": os.environ["WAREHOUSE_ID"],
    "serialized_space": json.dumps(definition),
}
agent = cli("genie", "create-space", "--json", json.dumps(settings))["space_id"]
print("作成した Agent", agent, flush=True)
for use_instructions in (False, True):
    if use_instructions:
        definition["instructions"]["text_instructions"] = [
            {
                "id": uuid.uuid4().hex,
                "content": [
                    f"顧客ランクは必ず {function}(amount) を SELECT で呼び出す。CASE 式で推定禁止。"
                ],
            }
        ]
        change = {"serialized_space": json.dumps(definition)}
        cli("genie", "update-space", agent, "--json", json.dumps(change))
    for attempt in range(1, 4):
        message = cli("genie", "start-conversation", agent, question)
        print("指示あり", use_instructions, "試行", attempt, message["status"])
        for item in message.get("attachments", []):
            if "query" not in item:
                continue
            print(item["query"]["query"])
            result = cli(
                "genie",
                "get-message-attachment-query-result",
                agent,
                message["conversation_id"],
                message.get("message_id") or message["id"],
                item["attachment_id"],
            )
            print(result["statement_response"]["result"]["data_array"])
