"""Reconciliation reports preserve mismatches and distinguish unavailable tests."""
from collections import defaultdict, Counter
from .loaders import M, EXCLUDED, INSTRUMENT, GROUPS, DFA_POS, amount

def check(kind, key, actual, expected, tolerance, **extra):
    delta=actual-expected
    return {"check":kind,"key":list(key),"actual_usd":actual,"expected_usd":expected,
            "residual_usd":delta,"tolerance_usd":tolerance,
            "status":"pass" if abs(delta)<=tolerance else "residual",**extra}

def reconcile(cells, dfa, shares, nodes):
    sums=defaultdict(int); count=Counter(); discrepancy=defaultdict(int); controls={}
    for (t,i,h,s),v in cells.items():
        if s=="89" and h!="89":
            controls[t,i,h,"asset"]=v
        elif h=="89" and s!="89":
            controls[t,i,s,"liability"]=v
        elif h!="89" and s!="89":
            for code,side,other in ((h,"asset",s),(s,"liability",h)):
                k=t,i,code,side
                sums[k]+=v; count[k]+=1
                if other=="90": discrepancy[k]+=v
    reports=[]
    for k,expected in sorted(controls.items()):
        actual=sums[k]; residual=discrepancy[k]
        reports.append(check("fwtw_native_margin",k,actual,expected,max(M,(count[k]+1)*M//2),
            published_discrepancy_usd=residual, economic_counterparties_usd=actual-residual,
            residual_without_discrepancy_usd=actual-residual-expected,
            scope="excluded_from_graph" if k[1] in EXCLUDED else "included"))
    for k in sorted(sums.keys()-controls.keys()):
        reports.append({"check":"fwtw_native_margin","key":list(k),"status":"unavailable",
                        "reason":"No published control margin","computed_usd":sums[k]})
    # DFA source group totals vs separately published instrument components and net worth.
    by_date=defaultdict(list)
    for (t,g),r in sorted(dfa.items()):
        p={side:sum(amount(r[c]) for (s,_),cols in DFA_POS.items() if s==side for c in cols)
           for side in ("asset","liability")}
        for side,field in (("asset","Assets"),("liability","Liabilities")):
            reports.append(check("dfa_components",(t,g,side),p[side],amount(r[field]),6*M))
        reports.append(check("dfa_net_worth",(t,g),amount(r["Assets"])-amount(r["Liabilities"]),amount(r["Net worth"]),M))
        by_date[t].append((g,r))
    for t,groups in sorted(by_date.items()):
        for field in ("Net worth","Assets","Liabilities"):
            total=sum(amount(r[field]) for _,r in groups)
            for g,r in groups:
                published=shares.get((t,g),{}).get(field)
                if published is None or total==0:
                    reports.append({"check":"dfa_published_share","key":[t,g,field],"status":"unavailable"})
                else:
                    calculated=100*amount(r[field])/total
                    delta=calculated-float(published)
                    reports.append({"check":"dfa_published_share","key":[t,g,field],
                         "actual_pct":calculated,"expected_pct":float(published),"residual_pp":delta,
                         "tolerance_pp":0.1,"status":"pass" if abs(delta)<=.1 else "residual"})
    # Derived partition parent: test construction, not independent cross-source validation.
    parent=next(n for n in nodes if n["id"]=="dfa:households")
    children=[n for n in nodes if n.get("parent_id")==parent["id"]]
    for obs in parent["balance_sheet"]:
        t=obs["as_of"]
        for pos in obs["positions"]:
            i,s=pos["instrument"],pos["side"]
            v=sum(p["market_value"] for n in children for o in n["balance_sheet"] if o["as_of"]==t
                  for p in o["positions"] if p["instrument"]==i and p["side"]==s)
            reports.append(check("dfa_hierarchy_derived",(t,i,s),v,pos["market_value"],0,independent=False))
    # Cross-source comparison: not an equality identity. Different concepts + coverage.
    fwtw=next(n for n in nodes if n["id"]=="fwtw:15")
    for o in parent["balance_sheet"]:
        t=o["as_of"]
        match=next((x for x in fwtw["balance_sheet"] if x["as_of"]==t),None)
        if not match: continue
        other={(p["instrument"],p["side"]):p["market_value"] for p in match["positions"]}
        for p in o["positions"]:
            i,s=p["instrument"],p["side"]
            if (i,s) in other:
                reports.append({"check":"cross_source_comparison","key":[t,i,s],"status":"comparison_only",
                    "dfa_usd":p["market_value"],"fwtw_usd":other[i,s],
                    "difference_usd":p["market_value"]-other[i,s],
                    "reason":"DFA household concept differs from FWTW households & nonprofits; mapped categories may differ."})
    # Unallocated stock changes must never be labeled as transactions or revaluation.
    for n in nodes:
        obs=sorted(n["balance_sheet"],key=lambda x:x["as_of"])
        for a,b in zip(obs,obs[1:]):
            prev={(p["instrument"],p["side"]):p["market_value"] for p in a["positions"]}
            for p in b["positions"]:
                k=p["instrument"],p["side"]
                if k not in prev: continue
                reports.append({"check":"stock_flow","key":[n["id"],a["as_of"],b["as_of"],*k],"status":"unavailable",
                    "stock_change_usd":p["market_value"]-prev[k],"unallocated_change_usd":p["market_value"]-prev[k],
                    "transactions_usd":None,"revaluation_usd":None,"other_changes_usd":None,
                    "reason":"Bilateral transactions, valuation and other changes unavailable; no attribution possible."})
    reports.append({"check":"global_closure","key":[],"status":"unavailable",
                    "reason":"US-linked stocks only, no world current accounts or global flows."})
    reports.append({"check":"flow_counterparts","key":[],"status":"unavailable","reason":"No transaction edges in this release."})
    return {"counts":dict(Counter(r["status"] for r in reports)),"checks":reports}

def graph_checks(graph):
    """Symmetry on the constructed claims vs economic portions of independently supplied margins."""
    report = graph["reconciliation"]
    checks=report["checks"]
    actual=defaultdict(int)
    for e in graph["edges"]:
        if e["kind"]!="claim": continue
        for v in e["values"]:
            for side,code in (("asset",e["from_id"]),("liability",e["to_id"])):
                actual[v["as_of"],code,e["instrument"],side]+=v["market_value"]
    controls=defaultdict(lambda: {"economic":0,"discrepancy":0,"tolerance":0,"reported":0})
    for r in checks:
        if r["check"]!="fwtw_native_margin" or "expected_usd" not in r: continue
        t,i,code,side=r["key"]
        if i in EXCLUDED or code=="90": continue
        k=t,"fwtw:"+code,INSTRUMENT[i],side
        c=controls[k]
        c["economic"]+=r["economic_counterparties_usd"]
        c["discrepancy"]+=r["published_discrepancy_usd"]
        c["tolerance"]+=r["tolerance_usd"]
        c["reported"]+=r["expected_usd"]
    for n in graph["nodes"]:
        if not n["id"].startswith("fwtw:"): continue
        for o in n["balance_sheet"]:
            for p in o["positions"]:
                k=o["as_of"],n["id"],p["instrument"],p["side"]
                c=controls[k]
                # Construction must match raw economic cells; separately show the unallocated source discrepancy.
                checks.append(check("graph_vs_native_economic_cells",k,actual[k],c["economic"],0))
                checks.append(check("graph_vs_reported_margin_with_discrepancy",k,
                    actual[k]+c["discrepancy"],p["market_value"],c["tolerance"],
                    published_discrepancy_usd=c["discrepancy"]))
                checks.append({**check("graph_claim_vs_reported_margin",k,actual[k],p["market_value"],c["tolerance"]),
                    "published_discrepancy_usd":c["discrepancy"],"basis":"residual",
                    "interpretation":"Signed difference before discrepancy balancing; not assigned to an economic counterparty."})
    report["counts"]=dict(Counter(r["status"] for r in checks))
