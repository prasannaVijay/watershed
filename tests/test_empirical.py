import csv
import json
import os
import tempfile
import unittest
import zipfile
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from watershed.loaders import M, amount, date, read_fwtw, fwtw_graph, dfa_graph, GROUPS, read_dfa, DFA_POS
from watershed.sources import sha256, acquire, SOURCES, VINTAGE
from watershed.reconcile import reconcile, graph_checks
from watershed.validation import validate
from watershed.cli import query

ROOT=Path(__file__).resolve().parents[1]
T="2026-09-30"
MANIFEST={name:{"url":url,"sha256":h,"vintage":VINTAGE,"retrieved_at":"2026-12-26T15:42:30+00:00"} for name,(url,h) in SOURCES.items()}

def fixture():
    data={(T,"30611","15","31"):100*M,(T,"30611","26","31"):50*M,
          (T,"30611","90","31"):7*M,(T,"30611","26","15"):-2*M,
          (T,"30611","15","89"):100*M,(T,"30611","26","89"):48*M,
          (T,"30611","90","89"):7*M,(T,"30611","89","31"):157*M,
          (T,"30611","89","15"):-2*M,
          (T,"30110","15","26"):4*M}
    names={"15":"Households & nonprofits","31":"Federal Govt.","26":"Rest of World","89":"Total","90":"Discrepancy"}
    rows={}
    for g in GROUPS:
        r={col:"1" for cols in DFA_POS.values() for col in cols}
        for side,field in [("asset","Assets"),("liability","Liabilities")]:
            r[field]=str(sum(len(cols) for (s,_),cols in DFA_POS.items() if s==side))
        r["Net worth"]=str(int(r["Assets"])-int(r["Liabilities"]));r["Household count"]="10"
        rows[T,g]=r
    shares={(T,g):{"Net worth":"20","Assets":"20","Liabilities":"20"} for g in GROUPS}
    nodes,edges=fwtw_graph(data,names,MANIFEST)
    nodes+=dfa_graph(rows,MANIFEST)
    graph={"metadata":{"periods":[T]},"nodes":nodes,"edges":edges,
           "reconciliation":reconcile(data,rows,shares,nodes)}
    graph_checks(graph)
    return graph

class LoaderTests(unittest.TestCase):
    def test_units_and_date(self):
        self.assertEqual(date("2026:Q3"),T);self.assertEqual(amount("-1.25"),-1250000)
        with self.assertRaises(ValueError):date("2026Q5")
        with self.assertRaises(ValueError):amount("NaN")

    def test_fwtw_csv_signed_and_window(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.csv";p.write_text("Instrument Name,Instrument Code,Holder Name,Holder Code,Issuer Name,Issuer Code,Date,Level\nTreasury Securities,30611,Rest of World,26,Federal Govt.,31,2026Q3,-3\nTreasury Securities,30611,Rest of World,26,Federal Govt.,31,2025Q3,99\n")
            cells,_,_=read_fwtw(p,T,T);self.assertEqual(cells[T,"30611","26","31"],-3*M)
            p.write_text(p.read_text()+p.read_text().splitlines()[1]+"\n")
            with self.assertRaisesRegex(ValueError,"Duplicate"):read_fwtw(p,T,T)

    def test_unknown_instrument_fails(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.csv";p.write_text("Instrument Name,Instrument Code,Holder Name,Holder Code,Issuer Name,Issuer Code,Date,Level\nUnknown,99999,A,15,B,31,2026Q3,1\n")
            with self.assertRaisesRegex(ValueError,"Unmapped"):read_fwtw(p,T,T)

    def test_dfa_zip_reads_detail_and_shares(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"dfa.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("dfa-networth-levels-detail.csv","Date,Category,Assets\n2026:Q3,TopPt1,10\n")
                z.writestr("dfa-networth-shares.csv","Date,Category,Assets\n2026:Q3,TopPt1,10\n")
            rows,shares=read_dfa(p,T,T);self.assertEqual(rows[T,"TopPt1"]["Assets"],"10")
            self.assertEqual(shares[T,"TopPt1"]["Assets"],"10")

    def test_immutable_source_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x";p.write_bytes(b"abc")
            with patch("watershed.sources.SOURCES",{"x":("https://example.test/x",sha256(p))}):
                m=acquire(d,offline=True);self.assertIsNone(m["x"]["retrieved_at"])
                p.write_bytes(b"revised")
                with self.assertRaisesRegex(ValueError,"checksum"):acquire(d,offline=True)

class GraphTests(unittest.TestCase):
    def setUp(self):self.g=fixture()
    def test_schema_and_financial_semantics(self):
        counts=validate(self.g,ROOT/"schema")
        self.assertEqual(counts["edge_kinds"],{"claim":3})
        self.assertFalse(any("90" in (e["from_id"].split(":")[-1],e["to_id"].split(":")[-1]) for e in self.g["edges"]))
        e=next(e for e in self.g["edges"] if e["from_id"]=="fwtw:26" and e["to_id"]=="fwtw:15")
        self.assertEqual(e["values"][0]["market_value"],-2*M)
        self.assertEqual(e["values"][0]["provenance"]["basis"],"imputed")
        self.assertTrue(all(o["revaluation"] is None for n in self.g["nodes"] for o in n["balance_sheet"]))
    def test_residual_is_not_counterparty(self):
        r=next(r for r in self.g["reconciliation"]["checks"] if r["check"]=="fwtw_native_margin" and r["key"]==[T,"30611","31","liability"])
        self.assertEqual(r["status"],"pass");self.assertEqual(r["published_discrepancy_usd"],7*M)
        self.assertEqual(r["residual_without_discrepancy_usd"],-7*M)
        graph=next(r for r in self.g["reconciliation"]["checks"] if r["check"]=="graph_claim_vs_reported_margin" and r["key"]==[T,"fwtw:31","debt_securities","liability"])
        self.assertEqual(graph["residual_usd"],-7*M)
        self.assertEqual(graph["status"],"residual")
    def test_wealth_is_separate_and_sums(self):
        result=query(self.g,"wealth")
        self.assertEqual(len(result),5);self.assertAlmostEqual(sum(r["share_pct"] for r in result),100)
        self.assertTrue(all(e["from_id"].startswith("fwtw:") for e in self.g["edges"]))
        self.assertEqual(len(query(self.g,"cross-border")),2)
    def test_bad_edge_rejected(self):
        bad=deepcopy(self.g);bad["edges"][0]["from_id"]="missing"
        with self.assertRaisesRegex(ValueError,"Dangling"):validate(bad,ROOT/"schema")
        bad=deepcopy(self.g);bad["edges"][0]["values"][0]["as_of"]="not-date"
        with self.assertRaises(Exception):validate(bad,ROOT/"schema")
        bad=deepcopy(self.g);bad["edges"][0]["values"][0]["provenance"]["basis"]="observed"
        with self.assertRaisesRegex(ValueError,"estimated"):validate(bad,ROOT/"schema")
    def test_unavailable_not_zero(self):
        r=next(r for r in self.g["reconciliation"]["checks"] if r["check"]=="global_closure")
        self.assertEqual(r["status"],"unavailable")

@unittest.skipUnless((ROOT/"data/processed/graph.json").exists(),"Build real graph for integration test")
class EmpiricalIntegration(unittest.TestCase):
    def test_december_release(self):
        g=json.loads((ROOT/"data/processed/graph.json").read_text())
        self.assertEqual(g["metadata"]["vintage"],VINTAGE)
        self.assertEqual(g["metadata"]["periods"][-1],T)
        self.assertEqual(validate(g,ROOT/"schema")["edge_kinds"].keys(),{"claim"})
        self.assertTrue(all(r["status"]=="pass" for r in g["reconciliation"]["checks"] if r["check"] in ("fwtw_native_margin","graph_vs_native_economic_cells","graph_vs_reported_margin_with_discrepancy")))
        self.assertEqual(len(query(g,"wealth")),5)
        for name,(_,h) in SOURCES.items():self.assertEqual(g["metadata"]["sources"][name]["sha256"],h)

class PublishedMapTests(unittest.TestCase):
    def test_embedded_snapshot(self):
        import base64, gzip, re
        html=(ROOT/"docs/index.html").read_text()
        def decode(name):
            encoded=re.search('id="'+name+'">([^<]+)</script>',html).group(1)
            return gzip.decompress(base64.b64decode(encoded,validate=True))
        raw=decode("embedded-graph")
        g=json.loads(raw)
        self.assertEqual(g["metadata"]["vintage"],VINTAGE)
        self.assertEqual(g["metadata"]["periods"][-1],T)
        self.assertEqual(validate(g,ROOT/"schema")["edge_kinds"],{"claim":1990})
        self.assertEqual(decode("embedded-map"),(ROOT/"web/world.geojson").read_bytes())
        if (ROOT/"data/processed/graph.json").exists():
            self.assertEqual(raw,(ROOT/"data/processed/graph.json").read_bytes())

if __name__=="__main__":unittest.main()
