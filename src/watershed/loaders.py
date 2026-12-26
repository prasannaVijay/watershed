"""Fed inputs are in USD millions; graph schema values are nominal USD."""
import calendar
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import io
import zipfile
from .sources import provenance

M = 1_000_000
CATEGORIES = {
    "currency_and_deposits": ("30200", "30300", "30305", "40100"),
    "debt_securities": ("30691", "30611", "30617", "30620", "30630"),
    "loans": ("20500", "30680", "30660", "30672", "30651", "30654", "30655", "30656", "30690"),
    "equity_and_investment_fund_shares": ("30641", "30921", "30949", "30340", "30642", "30647", "30645"),
    "insurance_pension_standardized_guarantees": ("30400", "30500"),
    "other_accounts_receivable_payable": ("30700", "30780", "30923", "30940", "30900", "30930"),
}
INSTRUMENT = {code: category for category, codes in CATEGORIES.items() for code in codes}
EXCLUDED = {"30110": "Monetary gold and SDRs: combined F1 has no compatible ontology category; gold is not a claim on a counterparty."}
SNA = {
    "10":"S11","11":"S11","21":"S13","31":"S13","71":"S121","76":"S122","75":"S122",
    "74":"S122","47":"S122","65":"S124","55":"S124","56":"S124","64":"S124",
    "45":"S124","46":"S124","62":"S124","44":"S124","51":"S128","54":"S128","59":"S129","26":"S2",
    # HH code 15 includes nonprofits, not equivalent to S14 alone. Other financial
    # sectors and MMFs have no exact match in the current ontology enum.
}
GROUPS = {"TopPt1":"Top 0.1%", "RemainingTop1":"Next 0.9%", "Next9":"Next 9%",
          "Next40":"Next 40%", "Bottom50":"Bottom 50%"}
DFA_FILE = "dfa-networth-levels-detail.csv"
DFA_POS = {
    ("asset","non_financial_assets"): ("Nonfinancial assets",),
    ("asset","currency_and_deposits"): ("Deposits",),
    ("asset","debt_securities"): ("Debt securities",),
    ("asset","loans"): ("Loans (Assets)",),
    ("asset","equity_and_investment_fund_shares"): ("Corporate equities and mutual fund shares","Money market fund shares","Miscellaneous other equity"),
    ("asset","insurance_pension_standardized_guarantees"): ("Life insurance reserves","Annuities","DC pension entitlements","DB pension entitlements"),
    ("asset","other_accounts_receivable_payable"): ("Miscellaneous assets",),
    ("liability","loans"): ("Loans (Liabilities)",),
    ("liability","other_accounts_receivable_payable"): ("Deferred and unpaid life insurance premiums",),
}

def date(q):
    q = q.replace(":", "")
    if len(q) != 6 or q[4] != "Q" or q[5] not in "1234":
        raise ValueError(f"Invalid quarter: {q}")
    y, m = int(q[:4]), int(q[5])*3
    return f"{y:04d}-{m:02d}-{calendar.monthrange(y,m)[1]:02d}"

def amount(value):
    x = Decimal(value)*M
    if not x.is_finite() or x != x.to_integral_value():
        raise ValueError(f"Invalid USD million value: {value}")
    return int(x)

def sid(code):
    return f"fwtw:{code}"

def location(code):
    # Fed domestic accounting sectors, not geocoded entity locations.
    return {"granularity":"unknown"} if code in ("26","74") else {"country":"US","granularity":"country"}

def read_fwtw(path, start, end):
    """Keep actual signed cells, published row/column margins, and discrepancy separately."""
    cells, names, instruments = {}, {}, {}
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            t = date(r["Date"])
            if not start <= t <= end:
                continue
            i, h, s = r["Instrument Code"].zfill(5), r["Holder Code"].zfill(2), r["Issuer Code"].zfill(2)
            if i not in INSTRUMENT and i not in EXCLUDED:
                raise ValueError(f"Unmapped instrument: {i}")
            key = t,i,h,s
            if key in cells:
                raise ValueError(f"Duplicate FWTW key: {key}")
            cells[key] = amount(r["Level"])
            names[h], names[s] = r["Holder Name"], r["Issuer Name"]
            instruments[i] = r["Instrument Name"]
    if not cells:
        raise ValueError("No FWTW data in requested window")
    names["15"] = "Households & nonprofits"
    return cells, names, instruments

def fwtw_graph(cells, names, manifest):
    # Aggregate Fed codes only after reconciliation at native code level.
    claims, margins = defaultdict(list), defaultdict(list)
    for (t,i,h,s), v in sorted(cells.items()):
        if i in EXCLUDED:
            continue
        cat = INSTRUMENT[i]
        if h not in ("89","90") and s not in ("89","90"):
            claims[(h,s,cat,t)].append((i,v))
        elif s=="89" and h not in ("89","90"):
            margins[(h,t,cat,"asset")].append((i,v))
        elif h=="89" and s not in ("89","90"):
            margins[(s,t,cat,"liability")].append((i,v))
    edges = {}
    for (h,s,cat,t), components in sorted(claims.items()):
        val = sum(v for _,v in components)
        key = h,s,cat
        if key not in edges:
            edges[key] = {"kind":"claim","from_id":sid(h),"to_id":sid(s),"instrument":cat,"values":[]}
        edges[key]["values"].append({"as_of":t,"currency":"USD","market_value":val,
            "provenance":provenance(manifest,"fwtw_data.csv","FRB_FWTW",f"{h}:{s}:{cat}","imputed",
                fed_components=[{"instrument_code":i,"value_usd":v} for i,v in components],
                method="Fed estimated bilateral matrix; no cell-level observation status asserted")})
    positions = defaultdict(list)
    for (code,t,cat,side), comps in sorted(margins.items()):
        positions[code,t].append({"instrument":cat,"side":side,"market_value":sum(v for _,v in comps),
            "provenance":provenance(manifest,"fwtw_data.csv","FRB_FWTW",f"{code}:{side}:{cat}","observed",
            fed_components=[{"instrument_code":i,"value_usd":v} for i,v in comps],
            method="Published Financial Accounts margin; reported control, not necessarily directly measured")})
    nodes = []
    for code,label in sorted(names.items()):
        if code in ("89","90"):
            continue
        node = {"id":sid(code),"type":"sector","label":label,"sna_code":SNA.get(code),
            "parent_id":None,"location":location(code),"fed_sector_code":code,
            "map_region":"ROW" if code=="26" else "US_ACCOUNTS","balance_sheet":[]}
        for (c,t), pos in sorted(positions.items()):
            if c==code:
                node["balance_sheet"].append({"as_of":t,"currency":"USD","positions":pos,
                    "revaluation":None,"other_changes":None,
                    "provenance":provenance(manifest,"fwtw_data.csv","FRB_FWTW",f"{code}:published_margins","observed",
                    scope="Financial instruments mapped to Watershed; incomplete balance sheet")})
        nodes.append(node)
    return nodes, list(edges.values())

def read_dfa(path, start, end):
    with zipfile.ZipFile(path) as z:
        with z.open(DFA_FILE) as f:
            rows = {}
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
                t = date(r["Date"])
                if start <= t <= end:
                    key = t,r["Category"]
                    if key in rows or key[1] not in GROUPS:
                        raise ValueError(f"Unexpected DFA group: {key}")
                    rows[key] = r
        with z.open("dfa-networth-shares.csv") as f:
            shares = {(date(r["Date"]),r["Category"]):r for r in csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig"))
                      if start <= date(r["Date"]) <= end}
    if not rows:
        raise ValueError("No DFA observations in requested window")
    return rows, shares

def dfa_graph(rows, manifest):
    nodes = [{"id":"dfa:households","type":"sector","label":"DFA households (wealth distribution)",
        "sna_code":"S14","parent_id":None,"location":{"country":"US","granularity":"country"},
        "map_region":"US_ACCOUNTS","balance_sheet":[],"scope":"DFA view; not additive with FWTW sectors"}]
    groups = {g:{"id":"dfa:"+g,"type":"partition","label":label,"parent_id":"dfa:households",
                 "partition_scheme":"wealth_percentile","sna_code":"S14","location":{"country":"US","granularity":"country"},
                 "map_region":"US_ACCOUNTS","balance_sheet":[]} for g,label in GROUPS.items()}
    by_date=defaultdict(list)
    for (t,g),r in sorted(rows.items()):
        pos=[{"instrument":cat,"side":side,"market_value":sum(amount(r[k]) for k in cols),
              "source_columns":list(cols)} for (side,cat),cols in DFA_POS.items()]
        obs = {"as_of":t,"currency":"USD","positions":pos,"revaluation":None,"other_changes":None,
               "household_count":int(r["Household count"]),
               "provenance":provenance(manifest,"dfa.zip","FRB_DFA",f"{DFA_FILE}:{g}","imputed",
                 method="Fed DFA reconciled SCF distribution allocated to Financial Accounts aggregates")}
        groups[g]["balance_sheet"].append(obs)
        by_date[t].append(obs)
    for t,observations in sorted(by_date.items()):
        if len(observations)!=len(GROUPS):
            raise ValueError(f"Incomplete DFA partition at {t}")
        pos = defaultdict(int)
        for obs in observations:
            for p in obs["positions"]:
                pos[p["instrument"],p["side"]] += p["market_value"]
        nodes[0]["balance_sheet"].append({"as_of":t,"currency":"USD","revaluation":None,"other_changes":None,
             "household_count":sum(o["household_count"] for o in observations),
             "positions":[{"instrument":i,"side":s,"market_value":v} for (i,s),v in sorted(pos.items())],
             "provenance":provenance(manifest,"dfa.zip","FRB_DFA",f"{DFA_FILE}:sum_groups","imputed",
             method="Derived sum of five DFA groups; not independent control")})
    return nodes+list(groups.values())
