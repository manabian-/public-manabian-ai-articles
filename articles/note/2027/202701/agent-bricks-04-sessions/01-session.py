from base import *
import sys, asyncio

mode = sys.argv[1]
os.environ.pop("AGENT_MEMORY_STORE", None)
os.environ.pop("AGENT_SESSION_STORE", None)
S = os.getenv("SESSION_STORE")
M = os.getenv("MEMORY_STORE")
if mode.startswith("dur"):
    os.environ["AGENT_SESSION_STORE"] = S
if mode == "labels":
    os.environ["AGENT_MEMORY_STORE"] = M
from agent import agent as ag


async def ask(a, sid, q, off=False):
    orig = ag.memory_tools
    if off:
        ag.memory_tools = lambda a: []
    try:
        g = await ag.create_agent_graph(a)
        tools = [t.name for t in ag.memory_tools(a)]
    finally:
        ag.memory_tools = orig
    log(
        "input",
        mode=mode,
        actor=a,
        sid=sid,
        prompt=q,
        tools=tools,
        cp=type(g.checkpointer).__name__,
    )
    try:
        r = await asyncio.wait_for(
            g.ainvoke(
                {"messages": [{"role": "user", "content": q}]}, ag.thread_config(sid, a)
            ),
            100,
        )
        msgs = r["messages"]
        log(
            "output",
            actor=a,
            sid=sid,
            text=msgs[-1].content,
            steps=[
                (x.type, x.name, x.content, getattr(x, "tool_calls", None))
                for x in msgs
            ],
        )
    except Exception as e:
        log("fail", actor=a, error=str(e)[:450])


def inspect(a, sid, word):
    items = [
        x.data for x in k.list_session_items("session-stores/" + S + "/sessions/" + sid)
    ]
    log(
        "check",
        actor=a,
        sid=sid,
        count=len(items),
        found=any(
            word.encode() in __import__("base64").b64decode(x["value"]["data"])
            for x in items
            if x.get("channel") == "messages" and isinstance(x.get("value"), dict)
        ),
        keys=list(items[0]) if items else [],
    )


async def main():
    if mode != "labels":
        path = mode[:3] + ".state"
        if mode.endswith("1"):
            a = "example-" + mode
            sid = uid()
            word = "Mint" + uid()[:7]
            json.dump([a, sid, word], open(path, "w"))
            await ask(a, sid, "My test code is " + word + ". Reply only OK.")
            if mode.startswith("dur"):
                inspect(a, sid, word)
            await ask(a, sid, "What was my test code? If unknown say UNKNOWN.")
            await ask(a, uid(), "What was my test code? If unknown say UNKNOWN.")
        else:
            a, sid, word = json.load(open(path))
            if mode.startswith("dur"):
                inspect(a, sid, word)
            await ask(a, sid, "What was my test code? If unknown say UNKNOWN.")


asyncio.run(main())
