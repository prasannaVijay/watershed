# Watershed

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
docs/         Ontology and design notes
schema/       JSON Schema definitions for nodes and edges
data/raw/     Immutable source pulls, keyed by source + vintage
data/processed/  Reconciled graph builds
src/watershed/   Loaders, reconciliation, query layer
```

## Status

Pre-alpha. Schema definition in progress; no data loaded yet.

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
