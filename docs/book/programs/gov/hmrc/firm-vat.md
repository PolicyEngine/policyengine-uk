# Firm-level VAT

```{note}
**Partly modelled.** PolicyEngine UK now has a `Firm` entity and firm-side
VAT rules (see [Firms](../../../usage/firms.md)): the registration threshold
(`gov.hmrc.vat.registration.threshold`, £90,000 since 1 April 2024),
the deregistration threshold for a firm liable to be registered last year,
output VAT on standard- and reduced-rated supplies, recoverable input VAT
with a partial exemption share, net liability (`firm_vat`) and the flat
rate scheme, including the limited cost trader rate. Supplies are firm
inputs; the sector-driven supply split, VAT groups, cross-border rules and
a calibrated firm dataset are not yet modelled. The household-side `vat`
variable is unchanged, and firm-side VAT is not yet linked to it. Tracked
in [#1320](https://github.com/PolicyEngine/policyengine-uk/issues/1320).
The design notes below predate the implementation: the `Firm` entity was
built as a population of its own, with no person members, rather than the
group entity with an owner role sketched under "Entity", and the variable
and parameter names differ.
```

## Why firm-level VAT?

Household-side VAT in PolicyEngine answers the question "what does this
household pay in VAT on the goods and services it buys?" but it can't
answer policy questions framed at the business side:

- How does changing the VAT registration threshold (£90,000 of taxable
  turnover since 1 April 2024) affect the number of firms in scope, and through
  them the consumer prices that households face?
- What's the revenue effect of moving a supply between standard, reduced
  and zero rates seen from the *supplier* side (input/output netting)?
- How does the flat-rate scheme distort the modelled compliance picture?

Closing those questions needs a separate entity that *carries* turnover,
sector, and registration status, and variables for input/output VAT and
net liability.

## Scope

### Phase 1: minimum viable product

1. **`Firm` entity** with the bare attributes needed for the threshold
   and rate questions: `firm_turnover`, `firm_industry_sector`,
   `firm_vat_registered`. Firms are linked to households for sole
   traders and partnerships (unincorporated business income flows
   already exist in the FRS) and stand alone for incorporated entities.
2. **Registration threshold logic**: a firm must register if its taxable
   turnover is more than a new `gov.hmrc.vat.firm.registration_threshold`
   parameter, or it can register voluntarily. The threshold has been
   £90,000 since 1 April 2024.
3. **Standard / reduced / zero-rated supply split** at the firm level,
   driven by sector-specific share parameters.
4. **`firm_vat_on_sales`** (output VAT) and **`firm_vat_on_purchases`**
   (input VAT), each computed from share-based decompositions of
   turnover and intermediate consumption.
5. **`firm_net_vat_liability`** = output VAT − input VAT.

### Phase 2: distributional refinements

- **Flat-rate scheme** for small businesses: now modelled, including the
  limited cost trader rate, with parameters under `gov.hmrc.vat.flat_rate`.
- **Partial exemption** (de minimis rules for exempt-versus-taxable
  splits): now modelled, with parameters under
  `gov.hmrc.vat.partial_exemption`.
- **VAT groups**: not yet modelled.
- **Cross-border VAT** after Brexit (Northern Ireland under the Windsor
  Framework, postponed VAT accounting on imports).

### Phase 3: incidence

- **Pass-through** of VAT rate changes to consumer prices, joining up
  the household-side `vat` variable and the firm-side
  `firm_net_vat_liability` through an explicit incidence assumption
  (already modelled in spirit via `vat_change` on the household side;
  Phase 3 promotes it to a first-class link).

## Implementation plan

### Entity

A new `Firm` entity in `policyengine_uk/entities.py` next to the
existing `Household`, `BenUnit`, `Person`:

```python
Firm = build_entity(
    key="firm",
    plural="firms",
    label="Firm",
    doc="A business entity that may register for VAT.",
    roles=[
        {
            "key": "owner",
            "plural": "owners",
            "label": "Owner",
            "doc": "Person who owns the firm.",
        }
    ],
    containing_entities=[],
)
```

The `containing_entities` set deliberately does *not* include
`household` because incorporated firms have no household; the link for
sole traders is via an explicit `firm_owning_household_id` input
variable rather than entity nesting. (The existing `Household` and
`BenUnit` entities list a `"state"` containing entity, but PolicyEngine UK
has no `state` entity, so the firm should not copy it.) In policyengine-core
only people can be members of a group entity, so the owner role holds people.
Core also places each person in exactly one instance of every group entity,
so a person cannot own two firms and everyone belongs to some firm: a
situation that lists firms gives anyone it leaves out a one-person firm, one
that lists households but no firms puts all its people in a single firm, and
a dataset build must assign every person a firm. The design therefore needs
a way to represent people who own no firm and incorporated firms with no
owner in the data.

### Variables

Under a new `variables/gov/hmrc/vat/firm/` tree:

- `firm_turnover` (input)
- `firm_industry_sector` (input, enum)
- `firm_vat_registered` (derived from turnover and the threshold; can
  also be set as input for voluntary registration)
- `firm_standard_rated_share`, `firm_reduced_rated_share`,
  `firm_zero_rated_share`, `firm_exempt_share` (derived from sector or
  input override)
- `firm_vat_on_sales` (output VAT)
- `firm_vat_on_purchases` (input VAT)
- `firm_net_vat_liability` (output − input)

The household-side `vat` variable stays untouched; the two sides only
meet in Phase 3.

### Parameters

The model's firm VAT parameters sit under `parameters/gov/hmrc/vat/`:

- `registration/threshold.yaml`: £90,000 from 1 April 2024.
- `registration/deregistration_threshold.yaml`: £88,000 from 1 April
  2024. `firm_vat_registered` reads it only for a firm flagged
  `firm_liable_to_be_vat_registered_last_year`, which stays registered
  while its turnover is above it (VATA 1994 Sch 1 para 4).
- Rates: the existing `standard_rate.yaml` and `reduced_rate.yaml`.
  Zero-rated supplies need no rate parameter.
- `flat_rate/`: the flat rate scheme's join and leave thresholds, the
  default sector rate and the limited cost trader rate.
- `partial_exemption/`: the de minimis limits and the rounding threshold.

The sector-driven supply split is not modelled: supplies are firm inputs.

### Tests

The YAML tests in `policyengine_uk/tests/policy/baseline/gov/hmrc/vat/firm/`
cover the registration and deregistration thresholds (turnover a penny
below, at and a penny above each, in 2023 and 2025), normal accounting, the
flat rate scheme and the partial exemption de minimis tests. A test against published HMRC VAT receipts awaits a
calibrated firm dataset.

## Data needs

This is the harder half of the project. Summary of where each Phase 1
component sits against our current data:

| Component | Public source | FRS coverage | Datalab source |
|-----------|---------------|--------------|----------------|
| Firm turnover distribution | ONS *UK business: activity, size and location* | sole-trader / partnership profit (not turnover) via FRS self-employment income | HMRC Datalab: anonymised VAT returns |
| Industry sector | SIC codes from ONS *Inter-Departmental Business Register (IDBR)* | main- or last-job SIC 2007 division only (`sic_industry_division`); no firm-level sector | HMRC Datalab |
| VAT registration share | HMRC *VAT statistics* (annual) | not in FRS | HMRC Datalab |
| Input VAT shares | ONS *Supply and Use tables* | not applicable | HMRC Datalab |

### Proposed imputation approach

1. Build a **synthetic firm panel** weighted to ONS *UK business:
   activity, size and location* counts by SIC sector and turnover band.
2. Attach to each firm a registration status, supply split, and
   intermediate-consumption ratio drawn from HMRC VAT statistics and
   ONS Supply and Use tables.
3. Calibrate the panel so that summed `firm_net_vat_liability` matches
   the HMRC VAT receipts outturn for the year.
4. For sole traders and partnerships, link the synthetic firm row back
   to the FRS household that owns it via self-employment income.

The companion repo [`policyengine/uk-vatlab`][vatlab] hosts the firm-level
VAT analysis files linked from #1333.

## Effort estimate

- Adding the `Firm` entity, `firm_turnover` input, threshold logic, and
  a single-rate liability variable: ~1–2 days.
- Phase 1 MVP (full Firm entity, sector-driven supply split, calibrated
  synthetic firm panel, threshold/rate tests, integration test against
  HMRC outturn): ~3–4 weeks, with most time on the data side.
- Phase 2: the flat-rate scheme and partial exemption are now modelled;
  VAT groups remain.
- Phase 3 (cross-side incidence): tied to the
  `consumer_incident_tax_revenue_change` infrastructure already in the
  repo; the link itself is small but the elasticity assumptions need
  agreement.

## Open questions

- Should the synthetic firm panel live in the data pipeline or in this
  repo? Recommendation: in the data pipeline
  ([Microcosm UK](https://github.com/PolicyEngine/microcosm)), with the
  rules variables here.
- Do we need to model Making Tax Digital filing-frequency mechanics, or
  is annualised liability sufficient for nowcasting purposes?
- HMRC Datalab access for anonymised VAT returns: pursue, or stick to
  ONS / public-aggregate calibration?

## References

- HMRC, [VAT rates](https://www.gov.uk/vat-rates) and [VAT thresholds](https://www.gov.uk/how-vat-works/vat-thresholds).
- [Value Added Tax Act 1994](https://www.legislation.gov.uk/ukpga/1994/23/contents): primary statute.
- HMRC, [VAT statistics](https://www.gov.uk/government/statistics/value-added-tax-vat-annual-statistics): annual outturn used for calibration.
- ONS, [UK business: activity, size and location](https://www.ons.gov.uk/businessindustryandtrade/business/activitysizeandlocation/datasets/ukbusinessactivitysizeandlocation): counts of VAT- and/or PAYE-based enterprises by industry (SIC) and turnover band from the Inter-Departmental Business Register (IDBR).
- ONS, [Supply and Use tables](https://www.ons.gov.uk/economy/nationalaccounts/supplyandusetables): intermediate consumption shares.
- Companion analysis repo: [`policyengine/uk-vatlab`][vatlab] (#1333).

[vatlab]: https://github.com/policyengine/uk-vatlab
