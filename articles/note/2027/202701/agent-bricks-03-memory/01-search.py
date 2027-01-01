from base import *

assert os.environ["MEMORY_STORE"]
assert not entries("exp-a") and not entries("exp-b")
actors = {"exp-a": "FlintOrchid", "exp-b": "MapleCyan"}
ids = {a: mem(a, v).name for a, v in actors.items()}


def search(a, q):
    r = k.search_memories(m, a, q)
    return r.as_dict() if hasattr(r, "as_dict") else [x.as_dict() for x in r]


for i in range(2):
    for a in actors:
        for b, q in actors.items():
            data = search(a, q)
            log(
                "search",
                actor=a,
                query=q,
                cycle=i,
                match=ids[b] in str(data),
                expected=a == b,
                data=data,
            )
