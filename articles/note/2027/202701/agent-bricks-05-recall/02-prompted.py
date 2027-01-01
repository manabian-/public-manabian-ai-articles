from base import *
import sys, asyncio

mode = "labels"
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


async def labels():
    for i in range(1, 4):
        for cond in ["yes", "empty", "off"]:
            a = f"example-{cond}-{i}"
            await ask(
                a,
                uid(),
                f"Look up my stored preferences first. Return only the product number to print on the shipping label for product {4821 + i}.",
                cond == "off",
            )
    await ask(
        "example-write",
        uid(),
        "Look up my stored preferences first. Return only the product number to print on the shipping label for product 7532.",
    )


asyncio.run(labels())
