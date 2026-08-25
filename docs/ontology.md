# Watershed Ontology

Version 0.1 — draft

## 1. The node rule

**A node is anything that has a balance sheet.** If it can own assets and owe liabilities,
it is a node. Everything else is an edge or an attribute.

### 1.1 Node levels

Nodes form a strict hierarchy. Three levels:

| Level | Meaning | Examples |
|---|---|---|
| `sector` | SNA institutional sector | Households, Non-financial corporations, Central bank, General government, Rest of world |
| `partition` | A slice of a sector | Households / top 0.1%; Households / bottom 50%; Corporations / manufacturing; Rest of world / Japan |
| `entity` | A named, identifiable actor | Apple Inc. (LEI HWUPKR0MPOU8FGXBT394), US Treasury |

**Hierarchy invariant:** every node's stocks and flows equal the sum of its children.
This is not tidiness — it is the primary cross-source validation. If the percentile
partitions of the household sector do not sum to the household sector total, one of the
two sources is wrong.

Partitions may slice along more than one dimension (wealth percentile *and* geography),
in which case each partitioning scheme is its own complete cover of the parent.

### 1.2 Sector taxonomy

Following SNA institutional sectors, with financial corporations expanded because the
subsectors behave very differently:

- `S11` Non-financial corporations
- `S121` Central bank
- `S122` Deposit-taking corporations (banks)
- `S124` Investment funds
- `S128` Insurance corporations
- `S129` Pension funds
- `S13` General government (sub-partitioned: central / state / local)
- `S14` Households
- `S15` Non-profit institutions serving households
- `S2` Rest of world

### 1.3 Node attributes

**Identity**
- `id` — stable internal identifier
- `type` — `sector` | `partition` | `entity`
- `parent_id` — null for roots
- `sna_code` — where applicable
- `lei` — GLEIF Legal Entity Identifier, for `entity` nodes
- `valid_from`, `valid_to` — nodes are born and die (firms merge, percentile definitions change)

**Location** — a nested object, not a flat string, with an explicit granularity field so
that coarse and fine data coexist without implying false precision:

```json
{
  "country": "US",
  "region": "US-CA",
  "county": "06085",
  "city": "Cupertino",
  "granularity": "city"
}
```

Identifiers are standardized: ISO 3166-1 for country, ISO 3166-2 for region, FIPS for
US counties, GeoNames for cities. Never free text.

Entity nodes carry **more than one location**, because the gap between them is often the
story:

- `legal_domicile` — where incorporated (Delaware, Cayman Islands)
- `operating_location` — where economic activity actually happens

Offshore structuring is precisely a divergence between these two. Claim edges carry their
own location as well — where the asset is *booked* — which may differ from both.

**Balance sheet at time `t`** — by instrument, following the SNA financial instrument
classification:

- `currency_and_deposits`
- `debt_securities`
- `loans`
- `equity_and_investment_fund_shares`
- `insurance_pension_standardized_guarantees`
- `financial_derivatives`
- `other_accounts_receivable_payable`
- `non_financial_assets` (real estate, durables, land)

Each split into `assets` and `liabilities`. **Net worth is derived, never stored** — a
stored net worth is a place for inconsistency to hide.

**Scale**
- `population` or `headcount` — required for per-capita comparison, which is the only
  honest way to compare a percentile node to a sector node

**Revaluation**
- `revaluation[t]` — change in the value of holdings with no counterparty and no
  transaction. Deliberately *not* an edge (see §2.4).

## 2. Edges

Three kinds. Keeping them separate is the central design decision.

### 2.1 Flow edges — money moved during a period

Directed A → B, typed by SNA transaction category:

*Income:* `wages`, `dividends`, `interest`, `rent`, `proprietors_income`
*Redistribution:* `taxes`, `social_contributions`, `social_benefits`, `capital_transfers`
*Real economy:* `consumption_expenditure`, `intermediate_purchases`, `investment`
*Financial:* `net_lending`, `asset_purchase`, `debt_repayment`, `equity_issuance`, `buyback`

Attributes: `from_id`, `to_id`, `transaction_type`, `instrument`, `amount`, `currency`,
`period_start`, `period_end`, `source`, `vintage`, `basis` (`observed` | `imputed` |
`residual`), `confidence`.

**Counterpart rule:** every flow edge has a counterpart. A purchase moves money one way and
goods or services the other. A loan moves money one way and creates a claim edge the other.
Unpaired flows are flagged by the reconciler.

### 2.2 Claim edges — A holds a claim on B at an instant

This is the answer to "where is money held." Money is never merely *held*; it is always a
claim on someone. A bank deposit is a claim on a bank. A bond is a claim on an issuer.
Even physical cash is a claim on the central bank.

Modeled as a **stable edge identity** (`from_id`, `to_id`, `instrument`) carrying a **time
series of values**, not a fresh edge per period.

Attributes: `from_id`, `to_id`, `instrument`, `values[]` where each entry is
`{as_of, market_value, currency, source, vintage}`, plus `booking_location`.

### 2.3 Control edges — A owns or controls B

Not money, but required to trace who ultimately benefits from a flow into a corporation.

Attributes: `from_id`, `to_id`, `ownership_pct`, `control_type`
(`direct` | `indirect` | `beneficial`), `valid_from`, `valid_to`, `source`, `vintage`.

### 2.4 Why revaluation is not an edge

When a stock doubles, no money moves, but the holder gets richer. There is no counterparty
and no transaction, so it cannot be a directed edge without inventing a fictitious sender.
It is a node-level change.

This is load-bearing for the project's core question. A tax cut at the top can produce
either (a) larger flow edges from corporations and top percentiles toward lower
percentiles, or (b) larger revaluation at the top. The model must make those two outcomes
structurally distinguishable, and separating flows from revaluations is how.

## 3. Temporal model

Each edge kind carries time differently:

| Edge kind | Temporal shape | Fields |
|---|---|---|
| Flow | Interval | `period_start`, `period_end` |
| Claim | Instant | `as_of` per value |
| Control | Validity range | `valid_from`, `valid_to` |

A **snapshot at `t`** is a query, not a stored object: claim edges evaluated at `t`,
control edges valid at `t`, and flow edges for the period ending at `t`.

Flows and claims check each other: flows during `(t, t+1]` plus revaluation must explain
the change in a claim edge's weight between `t` and `t+1`.

### 3.1 Bitemporality — period vs. vintage

Statistical agencies revise. A quarter's figure is published, revised, revised again, and
benchmark-revised years later. Every value therefore carries **two** timestamps:

- `period` — the time the value describes
- `vintage` — when the source published that value

This buys two things. Analyses become exactly reproducible as they would have appeared at
any past date. And revision magnitude becomes measurable — which matters directly here,
since a claim made on preliminary figures may not survive benchmark revision. FRED's
ALFRED archive is the canonical vintage source for US series.

## 4. Provenance and verification

Accounting identities *are* the verification method:

1. **Hierarchy** — children sum to parent (§1.1)
2. **Stock-flow** — `Stock(t+1) = Stock(t) + flows + revaluation + other` per node
3. **Bilateral symmetry** — every asset is someone's liability; A's claim on B appears on
   both balance sheets
4. **Global closure** — world current accounts should net to zero; sectoral balances sum
   to zero

Where these fail, the residual is a finding, not an error to be smoothed away. Zucman
identified roughly 8% of global household wealth as offshore precisely because reported
liabilities exceeded reported assets worldwide — the discrepancy *was* the discovery.

Every value therefore records `source`, `vintage`, `retrieved_at`, `source_hash`, and
`basis`. Imputed and residual values are never silently mixed with observed ones.
