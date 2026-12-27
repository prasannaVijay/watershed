# Empirical build: December 18, 2026

## Scope and semantics

The Federal Reserve [FWTW release](https://www.federalreserve.gov/releases/efa/fwtw.htm) and [DFA release](https://www.federalreserve.gov/releases/z1/dataviz/dfa/) were updated December 18, 2026. The default build processes 2024Q4 through 2026Q3 inclusive, using source files pinned by SHA-256. Change the date window with `--start` / `--end`. The raw files are not vendored. If the Fed updates its mutable download URLs, the loader refuses the wrong bytes; obtain the archived December release and place the exact files under `data/raw/2026-12-18/`. No automatic release relabeling takes place.

| Source | Use | Basis |
|---|---|---|
| FWTW bilateral cells | Outstanding claims, with stable holder/issuer/instrument identity | imputed (conservative: every matrix cell is a Fed estimate or part of an aggregated estimate) |
| FWTW reported margins (89) | Separate node asset/liability controls | observed in the limited sense of separately source-reported values; the underlying Accounts themselves may include estimates |
| FWTW discrepancy cells (90) | Accounting control and residual only | residual, never an economic actor |
| DFA wealth groups | Estimated household balance sheets; derived net worth | imputed |
| Quarterly stock changes | Difference between two claim observations | imputed, unallocated; not a transaction or revaluation |

The FWTW templates describe known relationships and proportional allocation. They are pinned with the raw data, but the loader does not assert individual cell observation status from them. Even a template-listed series can be apportioned, date-dependent, or aggregated with estimated components. To assert observed bilateral values in a future release, implement and verify cell-level lineage. This release does not create flow or control edges. No confidence probabilities are invented.

The claim edge direction follows the existing ontology: **holder → issuer**. That is a stock relationship, not the direction or amount of a payment during a quarter. Federal Reserve levels are retained even if negative (e.g. net reporting or estimation artifacts). UI arrows use signed totals; a negative arrow is dashed rather than silently inverted. FWTW level values are stored in the existing schema's `market_value` field as source-reported valuations (not necessarily mark-to-market). Every source million dollars is converted to nominal USD.

### Sector and instrument mapping

The Fed template's sector codes remain stable IDs `fwtw:<code>`. The SNA field is populated only where supported by the original schema and the Fed's sector taxonomy. Code 15 combines households *and nonprofits*, so it is not mapped to S14 alone. Codes 89/90 are not graph nodes. Code 74 covers banks in U.S.-affiliated areas; no country location is assigned. Financial Accounts "domestic" grouping for the map is the U.S. accounts perimeter, not a literal U.S. physical geolocation of all actors.

The explicit code-to-category table is in `src/watershed/loaders.py`. It follows instrument table categories F2–F8 (interbank assets are F2.1; intercompany FDI debt is F89, not reclassified to loans). F1 code 30110 combines monetary gold and SDRs. The original schema has no F1 category and monetary gold need not have a counterparty, so these cells are excluded from economic edges/positions, but reconciled at native-code level and recorded as an exclusion in metadata. No unknown codes are silently dropped. No derivative series is fabricated.

DFA details are from `dfa-networth-levels-detail.csv`, checked against `dfa-networth-shares.csv`. Only the mutually exclusive wealth-percentile scheme is loaded, rather than mixing overlapping race, income and age partitions. Categories use non-overlapping detailed columns; totals and subtotals are not double counted. Household counts are per observation (not population/headcount). The parent `dfa:households` is a derived sum; it is a separate statistical view and must not be added to FWTW totals. The FWTW household/nonprofit concept is not identical to DFA households. No proportional assignment of bilateral claims to wealth groups is attempted.

## Provenance and validation

All graph values carry a source identifier, units, reference date, vintage, source SHA-256, retrieval timestamp when known, basis and series identifier. Bilateral claim observations carry the list of underlying Fed instrument code/value pairs. DFA positions identify their source columns. The source manifest records URLs, hashes, sizes and vintage. Source files pre-staged without retrieval records retain a null retrieval time instead of inventing one.

The original node and edge JSON Schema files are unchanged. The Python validator resolves external JSON Schema references locally and enables date/time format checking. The graph-level validator checks unique IDs and claim identities, referenced endpoints, partition parent integrity/cycles, unique observation dates/vintages, and estimated claim basis. Additional metadata fields are permitted by existing schemas.

## Reconciliation

`data/processed/graph.json` contains a detailed report, not just pass/fail totals.

* Native FWTW: each holder/issuer/instrument margin is checked against its matrix cells, including the published 90 discrepancy where applicable. Tolerance allows for rounding to millions. Missing controls are unavailable. Both the discrepancy and the residual **without** it are stored.
* Graph-versus-native: mapped economic edge sums reconcile to source cells; the separate margin check includes discrepancy and rounding. The unbalanced difference versus reported margins is retained as a signed residual, not allocated to a fictitious actor.
* DFA: detail components reconcile to reported assets/liabilities; net worth identity and published shares are checked (0.1 percentage point tolerance for shares). Derived hierarchy checks validate construction, not independent estimates.
* Cross-source: compare overlapping DFA/FWTW household categories without forcing equality or netting the difference away. The source concepts differ.
* Stock-flow: records signed balance changes but marks transaction, revaluation, other changes and attribution as unavailable. No inference that change equals cash flow.
* Global closure and transaction counterparts: unavailable, as these inputs cover U.S.-linked claims rather than bilateral current accounts or transactions.

## Map

The initial map shows U.S. accounts and the rest-of-world aggregate. Only the U.S. is geographically resolved; the international aggregate is a labeled schematic waypoint, not a country or point estimate. Other countries are gray: no data, not zero. Signed claim-direction netting colors the U.S. region green when claims on the U.S. exceed U.S. claims abroad and red in the opposite case. The foreign aggregate badge has the opposite color. Directional arrows show outstanding balances, not transactions. Controls enable quarter and instrument filtering, and zooming/clicking reveals the domestic sector network and counterparties. Select any U.S. sector from the drill-down menu. Sector inset positions are schematic and never interpreted as cities or states. Selecting an entity opens a directional relationship diagram with one edge per counterparty and direction, summing signed outstanding claims across the selected asset types. All counterparties are available in scrollable lists, and within-sector claims are shown separately. Amounts are displayed to one decimal place in USD, K, M, B, or T; selecting an edge reveals its asset-type breakdown. Source links on each data panel and relationship point to the underlying Federal Reserve dataset. Wealth groups are available as a separate proportional bar chart with derived net worth and per-household amounts. Neither group estimates nor underlying assets receive fabricated geographic locations. Transaction/revaluation tabs explicitly show no data.

The local canvas uses a simplified Natural Earth 1:110m Admin-0 countries geometry, public-domain map data. Source: https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_admin_0_countries.geojson. Natural Earth is a basemap only, not a financial data source.

## Example queries

From the repository root after installation/build:

```bash
watershed query cross-border --quarter 2026Q3 --limit 10
watershed query claims --instrument debt_securities --quarter 2026Q3
watershed query stock-change --quarter 2026Q3 --limit 5
watershed query wealth --quarter 2026Q3
watershed query residuals --quarter 2026Q3
```

The last two answer how wealth is distributed across groups and what the claim/margin graph cannot allocate. Historical stock-change queries return no decomposition.

## Test and review

```bash
python -m unittest discover -s tests -v
node --check web/app.js
```

Two offline builds from the same source manifest produced byte-identical graph JSON. Use `watershed export-html` to create a portable standalone interactive review preview with embedded graph and map data.

The optional browser smoke test requires Playwright and a Chromium installation and runs against a locally served graph: `python tests/browser_smoke.py`. The browser smoke test passed using Chromium supplied by a temporary npm package when the standard Playwright browser download was blocked. Set `WATERSHED_CHROMIUM` to a local executable if needed.

The full processed graph JSON is ignored by Git. The compact, self-contained map published in the repository embeds its derived snapshot. Raw files are explicitly excluded in accordance with repository policy.

## Published map

Generate the GitHub Pages landing page with `watershed export-pages`. It embeds the exact derived graph and basemap in compressed form in `docs/index.html`. The published representation contains no raw downloads and uses the same UI and schema-validated values as the review build.
