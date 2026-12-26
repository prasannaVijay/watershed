# Watershed

[Explore the interactive financial atlas](https://prasannavijay.github.io/watershed/)

A graph model of how money flows, where it pools, and who holds claims on whom.

## Why

Claims about how money moves through an economy — trickle-down chief among them — are
usually argued without numbers. Watershed builds a reconciling, auditable graph so those
claims become empirical questions:

- Where does money go, and along which paths?
- Where is it held, and as a claim on whom?
- What is the difference in monetary weight between any two entities in the graph?
- After a change at the top (a tax cut, a buyback wave), do **flows** to lower percentiles
  increase, or does **revaluation** at the top increase?

That last distinction is the design's whole point, and the reason the model separates
flows from revaluations rather than lumping both into "money."

## Core principle

Money is not conserved. Banks create it when they lend, and the largest fortunes grow
mostly through asset revaluation rather than through money flowing to their owners. So
every node carries three distinct things:

| Concept | What it is | Modeled as |
|---|---|---|
| **Stock** | What a node holds and owes at an instant | Node balance sheet + claim edges |
| **Flow** | Money that moved during a period | Flow edges |
| **Revaluation** | Price change on what's held; no counterparty | Node-level attribute |

These are bound by the governing identity, which doubles as the integrity check:

```
Stock(t+1) = Stock(t) + inflows − outflows + revaluation + other_changes
```

A node that fails to reconcile means the data is wrong or something is unobserved.
Residuals are first-class outputs, not noise to be suppressed.

## Repository layout

```
docs/         Ontology, design notes and generated GitHub Pages map
schema/       JSON Schema definitions for nodes and edges
data/raw/     Immutable source pulls, keyed by source + vintage
data/processed/  Reconciled graph builds
src/watershed/   Loaders, reconciliation, query layer
```

## Status

Pre-alpha. First empirical build implemented for the December 18, 2026 Fed release.

## Standards this builds on

- **SNA 2008 / 2025** — institutional sectors and transaction taxonomy
- **Flow of Funds** (Fed Z.1, ECB, IMF global flow of funds) — who-lends-to-whom matrices
- **Distributional National Accounts** (WID; Fed Distributional Financial Accounts)
- **Stock-Flow Consistent modeling** (Godley & Lavoie) — the accounting backbone
- **FIBO** — existing financial-entity ontology, reused where possible
- **GLEIF LEI** — entity identifiers

## Licensing

| Path | License |
|---|---|
| `src/` | Apache-2.0 — see [`LICENSE`](LICENSE) |
| `schema/`, `docs/` | CC BY 4.0 — see [`LICENSE-DATA`](LICENSE-DATA) |
| `data/processed/` | CC BY 4.0 — see [`LICENSE-DATA`](LICENSE-DATA) |
| `data/raw/` | Not redistributed. Upstream terms in [`DATA_LICENSES.md`](DATA_LICENSES.md) |

Code is Apache-2.0 rather than MIT for the explicit patent grant, which institutional
contributors' legal teams generally clear without friction. The ontology is CC BY 4.0
because adoption is the point — cite it and use it.

Raw source data is fetched by loaders at build time, never vendored. See
[`DATA_LICENSES.md`](DATA_LICENSES.md) for per-source terms and attribution.

## First empirical financial graph (December 18, 2026)

The Fed FWTW and DFA releases now power an initial local graph and interactive world map.
Install and run from this repository:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
watershed build
watershed validate
watershed query cross-border --limit 5
watershed serve
```

Open **http://127.0.0.1:8000/web/**. To explore a prebuilt review bundle, skip the build
step and run `python -m http.server 8000 --bind 127.0.0.1` from the repository root instead.
Alternatively, open the standalone review HTML directly in your browser or generate it with
`watershed export-html`.
### GitHub Pages

The landing page is generated as `docs/index.html` from the same UI and derived graph,
with embedded gzip-compressed data so it requires no server, build-time network access,
or third-party libraries. It contains no original source downloads. Publish Pages from
`main` / `docs`. Regenerate it after a graph or UI change:

```bash
watershed build --offline
watershed export-pages
```

Commit the generated `docs/index.html` along with the code changes. It requires a modern
browser with native gzip decompression.

The default range is eight quarters ending 2026Q3; pass `--start 1989Q3` for more history.
Use `watershed build --offline` to rebuild from previously fetched and verified raw files.

**Important:** FWTW supplies estimated outstanding claim levels, not bilateral transactions or
revaluations. Geographic data resolves only U.S. accounts and an undivided rest-of-world
counterparty. The map is an exposure atlas today, with sector and wealth-group detail where
available; true money-flow arrows and country/state splits need additional data.

See [methodology and verification](docs/empirical-2026-12-18.md) for source hashes, mapping,
provenance, interpretation, limitations, reconciliation, queries and tests.
