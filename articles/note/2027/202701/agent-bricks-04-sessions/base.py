from databricks.sdk import WorkspaceClient
from databricks.sdk.service.agentkit import Session, SessionItem, ManagedMemoryEntry
import json, os, uuid, datetime, time

w = WorkspaceClient()
k = w.agent_kit
m = "memory-stores/" + os.getenv("MEMORY_STORE", "")
s = "session-stores/" + os.getenv("SESSION_STORE", "")


def log(label, **kw):
    d = dict(
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), event=label, **kw
    )
    with open("events.jsonl", "a") as f:
        print(json.dumps(d, ensure_ascii=False, default=str), file=f)
    print(label, str(kw)[:155], flush=True)


def uid():
    return str(uuid.uuid4())


def mem(a, txt, path="/preferences/label.md"):
    e = k.create_memory(m, ManagedMemoryEntry(actor_id=a, path=path, content=txt))
    log("create", actor=a, name=e.name, content=txt)
    return e


def entries(a):
    return [x.as_dict() for x in k.list_memories(m, a)]
