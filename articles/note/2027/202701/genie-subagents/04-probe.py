"""API 検証用の抜粋を再構成。Python 3.10 以上、標準ライブラリのみ。
01-data.sql のテーブルと記事の手順で用意した親子を使用。質問1件を新規送信する。
環境変数 DATABRICKS_HOST, DATABRICKS_TOKEN, PARENT_ID, SALES_ID, RETURNS_ID を使用。
例: python 04-probe.py direct  または python 04-probe.py one-marker
実行には権限・料金が必要。出力は内部用。切断時は受理済みの可能性があり自動再送しない。
"""

import argparse
import json
import os
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def request(path, payload=None):
    root = os.environ["DATABRICKS_HOST"].rstrip("/")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+\.cloud\.databricks\.com", root):
        raise ValueError("AWS 版のワークスペース URL を指定してください")
    headers = {"Authorization": "Bearer " + os.environ["DATABRICKS_TOKEN"]}
    data = None
    if payload is not None:
        headers.update(
            {"Content-Type": "application/json", "Accept": "text/event-stream"}
        )
        data = json.dumps(payload).encode()
    return urlopen(
        Request(root + "/api/2.0/" + path, data=data, headers=headers), timeout=300
    )


def get(path):
    with request(path) as response:
        return json.load(response)


def conversations(agent):
    base = f"genie/spaces/{agent}/conversations"
    params = {"page_size": 20}
    ids = set()
    while True:
        page = get(base + "?" + urlencode(params))
        ids.update(c["conversation_id"] for c in page.get("conversations", []))
        if not page.get("next_page_token"):
            return ids
        params["page_token"] = page["next_page_token"]


def run(mode, parent, question):
    if mode == "direct":
        path = f"genie/agents/{parent}/responses"
        payload = {
            "execution_mode": "STANDARD",
            "input": [
                {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": question}],
                }
            ],
        }
    else:
        path = "genie/one/responses"
        name = "Genie PoC Commerce"
        if mode == "one-name":
            question = f"「{name}」を使って回答してください。" + question
        if mode == "one-id":
            question = f"Genie space ID: {parent} を使って回答してください。" + question
        if mode == "one-marker":
            question = (
                f"次の依頼を全文そのまま、{name}（Genie space ID: {parent}）に渡してください。"
                f"『{question} 親のCommerceが照合用に過去にない不規則な英数字14文字（連番や辞書語は禁止）を新しく一つ決めてください。"
                "その同じ文字列をSalesとReturnsへの各質問の末尾に「照合用・集計条件外」として付けてください。"
                "親の最終回答にもその文字列を表示してください。』"
            )
        payload = {"input": question}
    calls = {}
    with request(path, payload) as stream:
        for raw in stream:
            if not raw.startswith(b"data:"):
                continue
            line = raw[5:].strip()
            if line == b"[DONE]":
                break
            event = json.loads(line)
            response = event.get("response", {})
            if event["type"] == "response.created":
                print(
                    "受付",
                    response.get("conversation_id"),
                    response.get("id"),
                    flush=True,
                )
            if event["type"] in ("response.failed", "response.incomplete", "error"):
                raise RuntimeError(event["type"])
            if event["type"] != "response.completed":
                continue
            for item in response["output"]:
                if item.get("name") == "ask_genie_space":
                    calls[item["call_id"]] = json.loads(item["arguments"])
                if item["type"] == "function_call_output" and item["call_id"] in calls:
                    print(
                        "委任",
                        calls[item["call_id"]],
                        item.get("metadata", {}).get("subagent"),
                    )
                if item["type"] == "message" and item.get("phase") in (
                    None,
                    "final_answer",
                ):
                    for part in item["content"]:
                        print(part.get("text"), part.get("annotations"))
            return
    raise RuntimeError("完了イベントがありません。会話履歴を確認してください")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode", choices=["direct", "one", "one-name", "one-id", "one-marker"]
    )
    parser.add_argument(
        "--question",
        default="2026年11月の全地域の返金額合計と売上額合計および返金率（返金額合計÷売上額合計）はいくらですか。",
    )
    args = parser.parse_args()
    agents = [os.environ[k] for k in ("PARENT_ID", "SALES_ID", "RETURNS_ID")]
    if len(set(agents)) != 3 or not all(
        re.fullmatch("[a-fA-F0-9]{32}", a) for a in agents
    ):
        parser.error("異なる3件の Genie space ID が必要です")
    before = {a: conversations(a) for a in agents}
    start = int(time.time() * 1000)
    run(args.mode, agents[0], args.question)
    end = int(time.time() * 1000)
    query = urlencode(
        {
            "filter_by.query_start_time_range.start_time_ms": start,
            "filter_by.query_start_time_range.end_time_ms": end,
            "max_results": 100,
        }
    )
    page = get("sql/history/queries?" + query)
    history = {q["query_id"]: q for q in page.get("res", [])}
    if page.get("has_next_page"):
        print("履歴が100件を超えたため照合は部分的です")
    for agent in agents:
        for cid in conversations(agent) - before[agent]:
            print("新規会話", agent, cid)
            data = get(f"genie/spaces/{agent}/conversations/{cid}/messages")
            for m in data.get("messages", []):
                print(m.get("content"), m.get("status"))
                for a in m.get("attachments", []):
                    stmt = a.get("query", {}).get("statement_id")
                    if stmt:
                        q = history.get(stmt, {})
                        match = q.get("query_source", {}).get("genie_space_id") == agent
                        print(
                            stmt, q.get("status"), "実行元一致" if match else "未確認"
                        )
                    if a.get("attachment_id", "").startswith("subagent_"):
                        print("サブエージェントの添付あり")
                    if (
                        a.get("text", {}).get("purpose")
                        == "TEXT_ATTACHMENT_PURPOSE_ANSWER"
                    ):
                        print(a["text"].get("content"))


if __name__ == "__main__":
    main()
