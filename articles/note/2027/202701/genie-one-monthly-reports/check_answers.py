"""Recheck the 15 saved responses. No network or API access required."""
from pathlib import Path
import json
from produce import normalize, unique

for method in "PSH":
    for case in ("normal","normal2","normal3","missing","boundary"):
        name=case.rstrip("23")
        answer=Path(f"answers/{method}-{case}.txt")
        raw=answer.read_text(encoding="utf-8").strip()
        try:
            json.loads(raw,object_pairs_hook=unique)
            direct=True
        except ValueError:
            direct=False
        source=f"{name}.csv"
        reference=f"reference/{name}.json"
        truth=normalize(source,reference)
        try:
            normalize(source,reference,answer,"plain" if method=="P" else "skill")
            passed=True
        except ValueError:
            passed=False
        # Examine aliases for diagnostics only. Do not pass this mapping to produce.py.
        parsed=json.loads(raw.removeprefix("```json").removesuffix("```"),object_pairs_hook=unique)
        rows=parsed.get("items",parsed.get("rows"))
        mapped=dict(month=parsed.get("month",parsed.get("target_month")),
                    items=[dict(id=r.get("id",r.get("number")),department=r["department"],
                                yen=r.get("yen",r.get("sales"))) for r in rows])
        match=json.dumps(mapped,sort_keys=True)==json.dumps(truth,sort_keys=True)
        print(answer.stem, "raw_json", direct, "strict_after_unwrap",passed,"data_with_aliases",match)
