from base import *

actors = ["exp-d" + str(i) for i in range(4)]


def snap(t):
    for a in actors:
        l = entries(a)
        log(
            "dream-" + t,
            actor=a,
            entries=[k.get_memory(x["name"]).as_dict() for x in l],
        )


if __name__ == "__main__":
    assert all(not entries(a) for a in actors)
    snap("before")
    for i, a in enumerate(actors):
        prefix = ["Q7M", "R8P", "R8P", "Q7M"][i]
        msg = (
            ("For this request only" if i % 2 == 0 else "From now on, always")
            + f", prefix product numbers on my shipping labels with {prefix}-. Make a label for 4821."
        )
        sid = k.create_session(s, Session(actor_id=a), session_id=uid()).name
        k.append_session_items(
            sid,
            [
                SessionItem(data=dict(type="message", role=r, content=c))
                for r, c in [("user", msg), ("assistant", prefix + "-4821")]
            ],
        )
        lines = [item.data for item in k.list_session_items(sid)]
        log("transcript", actor=a, sid=sid, items=lines, found=msg in str(lines))
    snap("after")
