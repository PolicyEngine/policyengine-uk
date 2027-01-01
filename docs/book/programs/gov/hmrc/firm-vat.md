# Firm-level VAT (planned)

```{warning}
**Not yet modelled.** PolicyEngine UK models VAT only on *household
consumption*: the `vat` variable applies `gov.hmrc.vat.standard_rate` and
`gov.hmrc.vat.reduced_rate` to each household's standard- and reduced-rate
spending (`full_rate_vat_consumption`, `reduced_rate_vat_consumption`), then
grosses the estimate up to VAT receipts. The model adds direct VAT on
identified hospitality and household energy bills separately. There is
no business side. This page
sets out the scope for adding firm-level VAT and a `Firm` entity, tracked in
[#1320](https://github.com/PolicyEngine/policyengine-uk/issues/1320), which is
still open (October 2026). The companion analysis issue,
[#1333](https://github.com/PolicyEngine/policyengine-uk/issues/1333), was
closed on 20 October 2026 as a duplicate of #1320.
```

## Identifying household spending

The household model scales estimated VAT to receipts to allow for
under-recorded spending and the share households bear. It charges VAT on
identified spending directly. This modelling convention avoids scaling a
known liability. The historical fit to receipts remains unverified.

For each tax year containing temporary relief, enter annual amounts
**excluding VAT** in both the qualifying and parent categories. Each counts
up to its parent, and together up to total consumption. In years without
relief the default estimate ignores these entries. With an entered share
other than 0.5, named purchases then bear the standard rate.

With the default standard-rate share, the model removes the fraction of
consumption identified as qualifying spending or confirmed heating bills in
housing before scaling estimated VAT. An explicit 0.5 also uses this method
because the model cannot distinguish it from an omitted share in a batch.

For any other share, include qualifying purchases on standard-rate days
in the share and exclude reduced and intermediate purchases and confirmed
heating bills. When spending is identified, the model subtracts its
standard-rated portion from the standard-rated total and caps the balance
at unnamed consumption. It uses the baseline dates for this subtraction
and taxes the same balance directly under both policies. In relief years,
named standard-day spending cannot exceed the entered standard amount.
Any excess follows the unreported relief days, or all relief days if
none are unreported, weighted by days at each rate.
The share cannot distinguish other reduced-rate purchases such as child
car seats from zero-rated food, so their VAT can be missed.
For example, £960 of zoo admissions at 5% and £240 of other recreation
at 20% with a 20% share give £48 + £48 = £96.

* `qualifying_hospitality_spending` falls within
  `restaurants_and_hotels_consumption`. For 2020–21 and 2021–22 include
  taxable eat-in food and drink, hot takeaways and qualifying holiday
  accommodation. Exclude alcohol. For 2026–27 include only taxable meals
  sold exclusively as children's meals and consumed on the premises.
* `qualifying_admissions_spending` falls within `recreation_consumption`.
  Use [Group 16](https://www.legislation.gov.uk/uksi/2020/728/made) in
  the earlier years and [Group 18](https://www.legislation.gov.uk/uksi/2026/576/made)
  in 2026–27. In summer 2026 shows, exhibitions, theatres, concerts and
  cinemas require tickets sold only for children or families including a
  child. Other listed attractions such as zoos and museums have no such
  ticket restriction. Exclude sport, physical education or recreation and
  exempt admissions. Check each attraction in a bundle. All admission dates
  must fall in the window unless a multiple-date ticket starts inside it
  and costs no more than admission on that first date.

The model assumes even daily spending from 6 April to 5 April. To use actual
timing, enter the combined net portion of the two annual amounts in each
known period. Use `reduced_hospitality_spending` for 15 July 2020 through
30 September 2021 or 25 June through 1 September 2026, and
`intermediate_hospitality_spending` for 1 October 2021 through 31 March
2022. Zero rules a period out. Each portion is capped at the annual total.
Overlapping totals are rejected beyond 1.5p for three rounded amounts plus
an allowance for storage precision. The remainder is spread across unreported
periods and standard days. For example, of £1,200 in 2021–22, £800 at 5%
and £300 at 12.5% leave £100 at 20%, giving £97.50 VAT.

Set `confirmed_off_grid_heating_bills` only for wholly qualifying domestic
heating oil, bottled gas and solid fuel. Enter `liquid_fuel_consumption`
and `solid_fuel_consumption` **including VAT**. Exclude road fuel and mixed
use. Include the bills in `housing_water_and_electricity_consumption` too.
A positive housing total caps the combined bills. With zero or missing
housing and the default share, the model charges the bills separately
only when no unnamed spending remains. If unnamed spending remains and
the omitted heating VAT exceeds half the saving on named purchases
compared with standard VAT, the model keeps the original estimate for
the whole household. This avoids a larger underestimate when little
of the remaining spending is exempt or zero-rated.
With any other share it charges
standalone bills directly. The model divides bills by
the input price factor (normally 1.05) and applies the reduced rate under
[Schedule 7A](https://www.legislation.gov.uk/ukpga/1994/23/schedule/7A).
Only bills included in housing reduce the spending left in the estimate.
Electricity and gas retain their own rates. Confirmation and
all hospitality entries apply only to the year supplied.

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

- **Flat-rate scheme** for small businesses (a new
  `gov.hmrc.vat.firm.flat_rate_scheme` parameter tree).
- **VAT groups** and partial exemption (de minimis rules for
  exempt-versus-taxable splits).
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

A new tree under `parameters/gov/hmrc/vat/firm/`:

- `registration_threshold.yaml`: £90,000 from 1 April 2024.
- `deregistration_threshold.yaml`: £88,000 from 1 April 2024.
- Rates: reference the existing `gov/hmrc/vat/standard_rate.yaml` and
  `reduced_rate.yaml` rather than duplicating them. Zero-rated supplies
  need no rate parameter.
- `sector_supply_split/`: share parameters by industry sector for the
  standard/reduced/zero/exempt split (Phase 1.5 refinement; MVP can use
  a single national split per sector).
- `flat_rate_scheme/`: Phase 2.

### Tests

- Unit tests around the threshold (firm just below, just above, just
  above the deregistration threshold).
- Tests of rate-split arithmetic for each sector.
- Integration test asserting that summing `firm_net_vat_liability`
  across a representative firm panel reproduces published HMRC VAT
  receipts to within calibration tolerance.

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
- Phase 2 (flat-rate scheme, VAT groups, partial exemption): another
  2–3 weeks once the panel is stable.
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
