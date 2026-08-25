# Upstream Data Licenses

Watershed derives from publicly published statistics. This file records the terms
under which each upstream source is used, and whether raw pulls may be redistributed.

**Policy:** `data/raw/` is gitignored and never committed. Loaders fetch from source at
build time rather than vendoring data. This keeps the repository clear of redistribution
questions regardless of upstream terms, and guarantees users get current vintages.

**Verification status** is tracked per source. Terms change; re-check before relying on
a row marked unverified. Nothing here is legal advice.

| Source | Covers | Terms (as understood) | Redistribute raw? | Verified |
|---|---|---|---|---|
| Federal Reserve Z.1 (Financial Accounts) | Sector balance sheets, flow of funds | US federal government work — public domain | Yes | ☐ |
| Federal Reserve DFA (Distributional Financial Accounts) | Household wealth by percentile | US federal — public domain | Yes | ☐ |
| FRED / ALFRED (St. Louis Fed) | Time series, data vintages | Free to use; some series carry third-party provider restrictions — check per series | Per series | ☐ |
| BEA (NIPA, regional accounts) | GDP, personal income, state/county | US federal — public domain | Yes | ☐ |
| IRS Statistics of Income | Income by state and ZIP | US federal — public domain | Yes | ☐ |
| US Treasury / TIC | Cross-border holdings | US federal — public domain | Yes | ☐ |
| Census / SIPP | Household detail | US federal — public domain | Yes | ☐ |
| OECD (ICIO, national accounts) | Cross-country, input-output | Open access since 1 Jul 2024; CC-BY by default for publications, data reusable incl. commercially with required citation | Yes, with attribution | ☑ (2026-08) |
| Eurostat | EU national accounts | Reuse permitted with attribution | Yes, with attribution | ☐ |
| ECB Data Portal | Euro-area financial accounts | Reuse permitted with attribution | Yes, with attribution | ☐ |
| BIS | Banking stats, debt securities | Reuse permitted with attribution; some datasets restricted | Check per dataset | ☐ |
| IMF (BOP, CPIS, CDIS) | Cross-border positions | Varies by product; some datasets restrict redistribution | Check per dataset | ☐ |
| World Inequality Database (WID) | Distributional national accounts | Open for research use with citation | Check | ☐ |
| GLEIF LEI | Entity identifiers | CC0 | Yes | ☐ |
| OpenCorporates | Company registry data | Mixed; API terms apply, share-alike on some data | No — API only | ☐ |
| OpenOwnership | Beneficial ownership | Open, attribution | Yes, with attribution | ☐ |
| SEC EDGAR / XBRL | Filings, financial statements | US federal — public domain | Yes | ☐ |
| ICIJ Offshore Leaks | Offshore entity structures | ODbL; specific ICIJ terms and ethical use conditions apply | Check terms | ☐ |
| WIOD / Eora / Exiobase | Global value chains | Academic licenses; Eora and Exiobase restrict commercial use | No | ☐ |
| UBS Global Wealth Report | Global wealth distribution | Proprietary — cite only, do not redistribute | No | ☐ |

## Rules of thumb

1. **US federal statistical output is public domain.** Fed, BEA, IRS, Treasury, SEC,
   Census. These are the safest foundation and also, conveniently, the deepest
   distributional data — a reason to build the US graph first.

2. **European agencies permit reuse with attribution.** Eurostat, ECB, and OECD are
   usable; the obligation is citation, not restriction.

3. **Commercial and academic-consortium data is cite-only.** UBS, Eora, Exiobase.
   Derive figures and cite them; do not republish the underlying tables.

4. **Facts vs. compilations.** Individual published figures are generally not
   copyrightable in the US. Structured compilations may attract database rights in the
   EU. Watershed's own contribution — the reconciliation, structure, and arrangement —
   is licensed under `LICENSE-DATA`.

5. **Record provenance for everything.** Every value in the graph carries `source`,
   `series_id`, `vintage`, `retrieved_at`, and `source_hash`. Attribution obligations are
   then satisfiable mechanically rather than by memory.

## Adding a source

When adding a loader, add a row above, set the verification box only after reading the
source's current terms, and add the required citation string to `NOTICE`.
