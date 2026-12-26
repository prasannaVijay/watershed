import json
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

def validate(graph, schema_dir):
    """Validate against unchanged repository schemas, then enforce graph-level integrity."""
    node,edge=(json.loads((Path(schema_dir)/f"{x}.schema.json").read_text()) for x in ("node","edge"))
    registry=Registry().with_resources([(s["$id"],Resource.from_contents(s)) for s in (node,edge)])
    nv,ev=(Draft202012Validator(s,registry=registry,format_checker=FormatChecker()) for s in (node,edge))
    ids=set()
    for n in graph["nodes"]:
        nv.validate(n)
        if n["id"] in ids: raise ValueError("Duplicate node")
        ids.add(n["id"])
        if n["type"]=="partition" and not n.get("parent_id"): raise ValueError("Partition without parent")
        times=[(o["as_of"],o["provenance"]["vintage"]) for o in n.get("balance_sheet",[])]
        if len(set(times))!=len(times): raise ValueError("Duplicate balance sheet time")
    by_id={n["id"]:n for n in graph["nodes"]}
    for n in graph["nodes"]:
        visited={n["id"]}; parent=n.get("parent_id")
        while parent:
            if parent not in ids or parent in visited: raise ValueError("Unknown parent or cycle")
            visited.add(parent); parent=by_id[parent].get("parent_id")
    identities=set()
    for e in graph["edges"]:
        ev.validate(e)
        if e["from_id"] not in ids or e["to_id"] not in ids: raise ValueError("Dangling edge")
        if e["kind"]=="claim":
            key=(e["from_id"],e["to_id"],e["instrument"])
            if key in identities: raise ValueError("Duplicate claim identity")
            identities.add(key)
            times=[(v["as_of"],v["provenance"]["vintage"]) for v in e["values"]]
            if len(set(times))!=len(times): raise ValueError("Duplicate claim time")
            if any(v["provenance"]["basis"]!="imputed" for v in e["values"]): raise ValueError("FWTW relationship must be marked estimated")
        elif e["kind"]=="flow":
            raise ValueError("This release does not support transaction edges")
    return {"nodes":len(ids),"edges":len(graph["edges"]),"edge_kinds":dict(Counter(e["kind"] for e in graph["edges"]))}
