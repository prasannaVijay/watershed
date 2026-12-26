"""Build, validate, query and serve the empirical graph."""
import argparse
import json
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from .sources import acquire, VINTAGE
from .loaders import read_fwtw, fwtw_graph, read_dfa, dfa_graph, date, EXCLUDED
from .reconcile import reconcile, graph_checks
from .validation import validate
from .preview import export_preview

def build(root, start, end, offline):
    raw=root/"data/raw"/VINTAGE
    manifest=acquire(raw,offline)
    cells,names,instruments=read_fwtw(raw/"fwtw_data.csv",start,end)
    rows,shares=read_dfa(raw/"dfa.zip",start,end)
    nodes,edges=fwtw_graph(cells,names,manifest)
    nodes+=dfa_graph(rows,manifest)
    graph={"metadata":{"vintage":VINTAGE,"currency":"USD","units":"nominal USD","sources":manifest,
           "periods":sorted({k[0] for k in cells}),"dfa_periods":sorted({k[0] for k in rows}),
           "excluded_instruments":EXCLUDED,"instrument_names":instruments,
           "coverage":"United States Financial Accounts sectors + rest of world aggregate; separate DFA wealth distribution",
           "transactions_available":False,"revaluations_available":False},
           "nodes":nodes,"edges":edges}
    graph["validation"]=validate(graph,root/"schema")
    graph["reconciliation"]=reconcile(cells,rows,shares,nodes)
    graph_checks(graph)
    out=root/"data/processed";out.mkdir(parents=True,exist_ok=True)
    p=out/"graph.json"; tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(graph,separators=(",",":"),allow_nan=False));tmp.replace(p)
    return graph

def query(graph, name, period=None, instrument=None, limit=10):
    period=period or graph["metadata"]["periods"][-1]
    labels={n["id"]:n["label"] for n in graph["nodes"]}
    if name=="wealth":
        result=[]
        for n in graph["nodes"]:
            if n.get("partition_scheme")!="wealth_percentile": continue
            for o in n["balance_sheet"]:
                if o["as_of"]!=period: continue
                net=sum(p["market_value"]*(1 if p["side"]=="asset" else -1) for p in o["positions"])
                result.append({"group":n["label"],"net_worth_usd":net,"households":o["household_count"]})
        total=sum(r["net_worth_usd"] for r in result)
        return [{**r,"share_pct":100*r["net_worth_usd"]/total if total else None,
                 "per_household_usd":r["net_worth_usd"]/r["households"] if r["households"] else None} for r in result]
    if name=="stock-change":
        periods=graph["metadata"]["periods"]
        index=periods.index(period)
        if index==0: return []
        before=periods[index-1]
        result=[]
        for e in graph["edges"]:
            if e["kind"]!="claim" or (instrument and e["instrument"]!=instrument): continue
            values={v["as_of"]:v["market_value"] for v in e["values"]}
            if before in values and period in values:
                result.append({"holder":labels[e["from_id"]],"issuer":labels[e["to_id"]],
                    "instrument":e["instrument"],"from_date":before,"to_date":period,
                    "stock_change_usd":values[period]-values[before],
                    "transactions_usd":None,"revaluation_usd":None,"other_changes_usd":None,
                    "basis":"imputed","interpretation":"unallocated stock change, not a transaction"})
        return sorted(result,key=lambda r:abs(r["stock_change_usd"]),reverse=True)[:limit]
    if name=="residuals":
        return sorted((r for r in graph["reconciliation"]["checks"] if r["status"]=="residual" and period in r["key"]),
                      key=lambda r:abs(r.get("residual_usd",0)),reverse=True)[:limit]
    result=[]
    for e in graph["edges"]:
        if e["kind"]!="claim" or (instrument and e["instrument"]!=instrument): continue
        if name=="cross-border" and ((e["from_id"]=="fwtw:26")== (e["to_id"]=="fwtw:26")): continue
        for v in e["values"]:
            if v["as_of"]==period:
                result.append({"holder":labels[e["from_id"]],"issuer":labels[e["to_id"]],
                    "instrument":e["instrument"],"claim_usd":v["market_value"],"basis":v["provenance"]["basis"]})
    return sorted(result,key=lambda r:abs(r["claim_usd"]),reverse=True)[:limit]

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.cwd(),help="Repository root")
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build");b.add_argument("--start",default="2024Q4");b.add_argument("--end",default="2026Q3");b.add_argument("--offline",action="store_true")
    sub.add_parser("validate")
    preview=sub.add_parser("export-html");preview.add_argument("--output",type=Path,default=Path("data/processed/watershed.html"))
    pages=sub.add_parser("export-pages");pages.add_argument("--output",type=Path,default=Path("docs/index.html"))
    q=sub.add_parser("query");q.add_argument("name",choices=["claims","cross-border","wealth","residuals","stock-change"]);q.add_argument("--quarter");q.add_argument("--instrument");q.add_argument("--limit",type=int,default=10)
    s=sub.add_parser("serve");s.add_argument("--port",type=int,default=8000)
    args=p.parse_args(argv);root=args.root.resolve()
    if args.command=="build":
        g=build(root,date(args.start),date(args.end),args.offline)
        print(json.dumps({"validation":g["validation"],"reconciliation":g["reconciliation"]["counts"]},indent=2))
    elif args.command=="export-html":
        print(export_preview(root,args.output if args.output.is_absolute() else root/args.output))
    elif args.command=="export-pages":
        print(export_preview(root,args.output if args.output.is_absolute() else root/args.output,compressed=True))
    elif args.command=="serve":
        print(f"Open http://127.0.0.1:{args.port}/web/ (Ctrl-C to stop)",flush=True)
        ThreadingHTTPServer(("127.0.0.1",args.port),partial(SimpleHTTPRequestHandler,directory=str(root))).serve_forever()
    else:
        g=json.loads((root/"data/processed/graph.json").read_text())
        result=validate(g,root/"schema") if args.command=="validate" else query(g,args.name,date(args.quarter) if args.quarter else None,args.instrument,args.limit)
        print(json.dumps(result,indent=2))

if __name__=="__main__":main()
