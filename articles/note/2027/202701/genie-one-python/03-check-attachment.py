"""承認済みの検証会話を読み取る。既存の CLI 認証を使い、データは変更しない。"""

import json
import os
import subprocess


def cli(*args):
    return json.loads(subprocess.check_output(["databricks", *args, "-o", "json"]))


agent = os.environ["GENIE_AGENT_ID"]
conversation = os.environ["CHILD_CONVERSATION_ID"]
before = os.environ["PARENT_REFERENCED_MESSAGE_ID"]
after = os.environ["APPROVED_MESSAGE_ID"]
if before == after:
    raise ValueError("この例は承認前後でメッセージが分かれた場合に使用します")

for message_id in (before, after):
    message = cli("genie", "get-message", agent, conversation, message_id)
    attachments = message.get("attachments", [])
    print("承認前" if message_id == before else "承認後", len(attachments), "件")

queries = [item for item in attachments if "query" in item]
if len(queries) != 1:
    raise ValueError("承認後の SQL 添付が 1 件のケースを指定してください")
item = queries[0]
statement = cli(
    "genie",
    "get-message-attachment-query-result",
    agent,
    conversation,
    after,
    item["attachment_id"],
)["statement_response"]
if statement["status"]["state"] != "SUCCEEDED":
    raise ValueError("実行結果が取得できませんでした")
if statement["statement_id"] != item["query"]["statement_id"]:
    raise ValueError("取得したクエリの ID が一致しません")
print("statement_id", statement["statement_id"])
print("行数", statement["manifest"]["total_row_count"])
# 単一列、単一行の合成データだけを照合する。値は表示しない。
if (
    statement["manifest"]["total_row_count"] != 1
    or statement["manifest"]["schema"]["column_count"] != 1
):
    raise ValueError("想定した1行1列の結果ではありません")
expected = os.environ["EXPECTED_RANK"]
if statement["result"]["data_array"] != [[expected]]:
    raise ValueError("実測値と期待値が一致しません")
print("ランク一致")
