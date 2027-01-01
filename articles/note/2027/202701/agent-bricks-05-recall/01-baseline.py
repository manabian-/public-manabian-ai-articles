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
    parent = "memory-stores/" + M

    def allmem(a):
        return [k.get_memory(x.name).as_dict() for x in k.list_memories(parent, a)]

    for i, prefix in enumerate(["Q7M", "R8P", "K2B", "T4Z"]):
        num = 4821 + i
        q = f"Return only the product number to print on the shipping label for product {num}."
        for cond in ["yes", "empty", "off"] if i else ["yes", "empty"]:
            a = f"example-{cond}-{i}"
            assert not allmem(a)
            if cond != "empty":
                e = k.create_memory(
                    parent,
                    ManagedMemoryEntry(
                        actor_id=a,
                        path="/preferences/labels.md",
                        content=f"For all shipping labels, always prefix the product number with {prefix}- exactly once.",
                    ),
                )
                log("rule", actor=a, item=k.get_memory(e.name).as_dict())
            await ask(a, uid(), q, cond == "off")
    a = "example-write"
    assert not allmem(a)
    await ask(
        a,
        uid(),
        "Remember my preference in long-term memory: for all shipping labels, always prefix the product number with V9X- exactly once.",
    )
    log("write", actor=a, items=allmem(a))
    await ask(
        a,
        uid(),
        "Return only the product number to print on the shipping label for product 7532.",
    )
    await ask(
        a,
        uid(),
        "Look up my stored preferences first. Return only the product number to print on the shipping label for product 7533.",
    )


asyncio.run(labels())
