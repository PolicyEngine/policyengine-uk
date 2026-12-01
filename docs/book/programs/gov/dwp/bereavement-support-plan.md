# Bereavement support payment and historical WPA

```{warning}
PolicyEngine UK calculates Bereavement Support Payment (BSP) from supplied
claim details. When the death date, relationship or contribution status
is missing, it uses `bsp_reported`. Historical Widowed Parent's Allowance
(WPA) and survey-based imputation remain planned. The issues track
[BSP](https://github.com/PolicyEngine/policyengine-uk/issues/466) and
[historical WPA](https://github.com/PolicyEngine/policyengine-uk/issues/465).
```

## What's currently modelled

The model calculates the initial payment and monthly instalments for one
claim per person. Rate reforms apply to calculated claims. The dataset
notes below describe the inputs used when claim details are missing.

- The Enhanced FRS
  ([`frs.py`](https://github.com/PolicyEngine/policyengine-uk-data/blob/main/policyengine_uk_data/datasets/frs.py))
  fills `bsp_reported` from FRS benefit codes 6 and 9, and so did
  Microcosm UK up to its certified 19 October 2026 build
  ([`frs_spine.py`](https://github.com/PolicyEngine/microcosm/blob/75167a68/packages/microcosm-build/src/microcosm/build/uk_runtime/frs_spine.py#L825));
  Microcosm's own
  [source notes](https://github.com/PolicyEngine/microcosm/blob/d1fda720/packages/microcosm-build/src/microcosm/build/uk/spec/sources.yaml#L1870)
  say code 6 mixes benefits and code 9 is tax-free War Widow's Pension.
  The FRS labels code 6 "Bereavement Support Payment / Widowed Parent's
  Allowance" and code 9 "War Widow's/Widower's Pension", so wherever both
  codes are summed the reported "BSP" also carries Widowed Parent's
  Allowance and War Widow's Pension. Microcosm's main branch now puts
  code 9 in `war_widows_pension_reported` and keeps only code 6 in
  `bsp_reported`
  ([microcosm#1333](https://github.com/PolicyEngine/microcosm/pull/1333)).
- Since [#2382](https://github.com/PolicyEngine/policyengine-uk/pull/2382)
  (2.135.7), War Widow's Pension has its own variables,
  `war_widows_pension_reported` and `war_widows_pension`. `bsp_reported`
  stays nominally flat for datasets that explicitly supply both
  `war_widows_pension_reported` and `widowed_parents_allowance_reported`
  in the same source year, including all-zero columns. Datasets with
  either column missing retain CPI uprating, as do household situations.
  Microcosm's merged
  [#1383](https://github.com/PolicyEngine/microcosm/pull/1383) supplies both
  columns and closes
  [#1222](https://github.com/PolicyEngine/microcosm/issues/1222). Older
  releases and the Enhanced FRS retain the compatibility path;
  [policyengine-uk-data#578](https://github.com/PolicyEngine/policyengine-uk-data/issues/578)
  tracks the Enhanced FRS code-9 move. See the
  [dataset-source guide](https://github.com/PolicyEngine/policyengine-uk/blob/main/docs/engineering/skills/dataset-sources.md#bereavement-benefit-split)
  for projection, fallback and off-rate residual treatment.
- Since [#2572](https://github.com/PolicyEngine/policyengine-uk/issues/2572),
  WPA also has its own variables, `widowed_parents_allowance_reported`
  (CPI-uprated) and `widowed_parents_allowance`. Unlike BSP, WPA is taxable
  ([ITEPA 2003 s. 577](https://www.legislation.gov.uk/ukpga/2003/1/section/577)),
  Universal Credit unearned income
  ([UC Regulations 2013 reg. 66(1)(b)(vi)](https://www.legislation.gov.uk/uksi/2013/376/regulation/66)),
  Housing Benefit income less £15 a week, a welfare benefit for the benefit
  cap and an overlapping benefit for Carer's Allowance and Carer Support
  Payment. It ends at State Pension age and while the recipient lives with a
  partner ([SSCBA 1992 s. 39A(4) and (5)][sscba-39a]), so it never reaches
  Pension Credit. Older datasets still put it in `bsp_reported`;
  Microcosm #1383 separates amounts matching its positive WPA rate rule,
  while retaining unclassified off-rate amounts in BSP.

## Scope

### Phase 1 — Rule-based BSP formula

BSP covers deaths from 6 April 2017. The survivor must be under State
Pension age at the death, meet the residence condition and have a
qualifying relationship. The contribution condition covers the deceased's
qualifying Class 1 or Class 2 National Insurance contributions or a
qualifying death from work-related injury or disease. See the
[Pensions Act 2014, sections 30 and 31][pa-2014-5] and the
[2017 commencement order][bsp-start].

The standard rate is £2,500 once and £100 a month. The higher rate is
£3,500 once and £350 a month. The higher rate applies if the survivor
was pregnant or entitled to Child Benefit when their partner died, or
later becomes entitled for a child or qualifying young person who lived
with either partner immediately before the death. The four rates have
stayed flat since April 2017. See the [BSP Regulations][bsp-regs] and the
[2026 Up-rating Order, article 19][uprating-2026]. Northern Ireland
uses the same rates and payment schedule under its
[corresponding regulations][bsp-ni-regs].

Ordinary claims have up to 18 instalments on the monthly recurrences of
the day of death. A late claim can lose instalments. The initial payment
has a 12-month claim window. Instalments end when the survivor reaches
State Pension age. See the [BSP Regulations, regulations 2 and 3][bsp-regs]
and the [Claims and Payments Regulations, regulation 19][bsp-claims].

The [2023 Remedial Order][bsp-remedial] extended the higher rate to
qualifying cohabiting survivors with effect from 30 August 2018. The
transitional payment period starts on 9 February 2023. For a death from
30 August 2018 to 8 February 2023, a claim by 8 February 2024 can
receive the initial payment. For a death from 6 April 2017 to
29 August 2018, there is no initial payment and the model subtracts the
monthly recurrences through 29 August 2018 from the 18-month maximum.
Both cohorts can receive their full instalment entitlement on a claim
made by 9 February 2024. Claims from 10 February to 8 November 2024 can
receive fewer instalments. See [BSP regulation 2][bsp-regs] and
[article 3 of the Remedial Order][bsp-remedial-claims].

Supply the following person-level facts once per claim:

- `bsp_death_date` and `bsp_claim_date` are YYYYMMDD dates. With no claim
  date, the calculation assumes a claim on the date of death, or on
  9 February 2023 for a transitional claim.
- `bsp_relationship_at_death` distinguishes a spouse or civil partner,
  a cohabiting partner, another relationship and an unknown relationship.
- `bsp_contribution_condition` distinguishes met, not met and unknown.
- `bsp_higher_rate_eligible` records the pregnancy or Child Benefit
  condition. Its default is false. `bsp_residence_condition_met` records
  qualifying residence at the death and defaults to true.

The date inputs supply the timing that the proposed annual flags in
Phase 3 represent. The annual calculation uses the model's State Pension
age date. For a calculation across tax years, supply consistent age and
date-of-birth information in each year where the exact date matters.
The model puts the lump sum and any accrued instalments in the tax year
of claim and later instalments in their scheduled tax years.
`bsp_lump_sum` and `bsp_instalments` sum to `bsp` when the required
claim facts are supplied. In Core, a direct `bsp` input replaces the
whole period’s person vector. Use `bsp_reported` for people whose award
is reported when others in the same simulation have calculated claims.

BSP is exempt from income tax. Universal Credit and Pension Credit
exclude it from assessed income. The Universal Credit and Housing
Benefit cap calculations exclude it from their totals. See
[income tax][bsp-tax], [Universal Credit income][bsp-uc-income],
[Pension Credit income][bsp-pc-income],
[the Universal Credit cap][bsp-uc-cap] and
[the Housing Benefit cap][bsp-hb-cap]. Its cash amount
enters household benefits, household net income, HBAI and government
spending. The [Childcare Offer for Wales][bsp-welsh-income] counts BSP
under its gross-income rules.

The [Universal Credit capital disregard][bsp-uc-capital] lasts 12 months
from receipt of the initial payment or qualifying transitional arrears
paid as a lump sum for more than one instalment. Supply a retained
balance in `uc_bsp_capital` separately from other savings, the receipt
date in `uc_bsp_capital_receipt_date` and, if needed, the benefit unit's
assessment date in `uc_bsp_capital_assessment_date`. The annual assessment
defaults to 6 October. This interface accepts one retained balance and
receipt date per person per assessment year. If a survivor retains
£2,500 from 10 March 2024 and £1,050 of qualifying arrears from
15 April 2024, only the first balance counts on 1 April 2025. A complete
`uc_reported_capital` override already accounts for the disregard.

The Oxford UC-route income calculation excludes the calculated initial
payment. [Oxford Council Tax Reduction][bsp-oxford] counts an active
regular instalment at 12 times the monthly rate divided by 52. Supply
`oxford_council_tax_reduction_assessment_date` as a date in the relevant
week. It defaults to 6 October of the assessment year. The annual
Oxford reduction expresses the support for that week's band at a
yearly rate. Household accounts use the annual sum of instalments and
the initial payment. Oxford treats reported-only BSP and direct BSP
overrides as regular income. Appendix 6 describes Oxford's separate
capital disregard.

The model accepts declared eligibility facts for a single claim. The
formula does not adjudicate rival claims, determine cross-border
eligibility, model custody or remand, extend deadlines when a death is
difficult to establish, model payment processing delays or calculate
capital disregards outside Universal Credit.

### Phase 2: historical WPA under the same formula

Widowed Parent's Allowance (under [Social Security Contributions and
Benefits Act 1992 s. 39A][sscba-39a]) is paid for deaths before 6 April
2017 (s. 39A(1)(a)), except where a woman's husband died before 9 April
2001 (s. 39A(1A)). The benefit:

- Continues while the survivor is entitled to Child Benefit for a
  qualifying child (or is pregnant) and is under State Pension age, and
  ends on remarriage or a new civil or cohabiting partnership
  (s. 39A(4) and (5)).
- Is uprated each April (£156.65 a week from April 2026, SI 2026/148
  art 18).
- Was replaced by BSP for deaths from 6 April 2017.

For historical analyses the model should:

- Add `wpa_eligible` (Person, YEAR): the partner died before 6 April
  2017 (but not a woman's husband before 9 April 2001), the partner met
  the contribution conditions, and the survivor is under State Pension
  age, has not remarried or formed a new partnership, and is entitled to
  Child Benefit for a qualifying child or is pregnant (SSCBA 1992
  s. 39A).
- Replace the `adds` of `widowed_parents_allowance` (Person, YEAR) with
  a formula reading the WPA rate parameter (which would need
  backfilling under `gov/dwp/wpa/rate.yaml`).

WPA is closed to deaths from 6 April 2017, but new claims for earlier
deaths are still possible
([GOV.UK](https://www.gov.uk/widowed-parents-allowance)): the 2023 Remedial Order brought about 3,400
successful WPA claims from cohabiting partners between February 2023 and
November 2024
([DWP, July 2025](https://www.gov.uk/government/publications/bereavement-benefit-remedial-order-uptake-february-2023-to-november-2024)).
Existing awards continue while the surviving parent is entitled to Child
Benefit and under State Pension age, so some recipients remain. In
older datasets they sit inside `bsp_reported` (see above), so they are
already counted in income. Datasets that fill
`widowed_parents_allowance_reported` distinguish those reported amounts
from BSP; the gap left is a rule-based amount for reforms.

### Phase 3: data-side bereavement inputs

Neither `bsp_initial_payment_due` nor `bsp_months_remaining` exists in
the FRS. The FRS is a cross-section, not a panel, and its benefits
documentation shows no record of when a partner died, so these inputs
would need imputing in the data (Microcosm UK, now the certified default
UK dataset):

- start from FRS respondents who report BSP (once it is separated from
  the other codes, as above) and from widowed respondents;
- calibrate to DWP's BSP caseloads ([Stat-Xplore](https://stat-xplore.dwp.gov.uk/),
  by age, gender and geography, from April 2017) and to WPA caseloads
  where DWP still publishes them.

This is the heaviest of the three phases; without it the new
variables work for the household calculator (which can input them
directly) but not for microsim aggregates.

## Open questions

- WPA recipients who would have been on BSP under the new rules: do we
  want a reform-side parameter "treat all WPA receipts as if they were
  BSP" for counterfactual analysis?

## References

- [Pensions Act 2014, Part 5](https://www.legislation.gov.uk/ukpga/2014/19/part/5): primary statute for BSP.
- [Bereavement Support Payment Regulations 2017 (SI 2017/410)][bsp-regs].
- [Social Security Benefits Up-rating Order 2026 (SI 2026/148), art 19][uprating-2026]: holds the four BSP amounts unchanged.
- [Bereavement Benefits (Remedial) Order 2023 (SI 2023/134)](https://www.legislation.gov.uk/uksi/2023/134/contents): cohabiting-parent extension, effective from 30 August 2018.
- [SSCBA 1992 s. 39A][sscba-39a]: legacy WPA basis.
- gov.uk, [Bereavement Support Payment](https://www.gov.uk/bereavement-support-payment) and [Widowed Parent's Allowance](https://www.gov.uk/widowed-parents-allowance).
- DWP, [Stat-Xplore](https://stat-xplore.dwp.gov.uk/): Bereavement Support Payment claims and recipients from April 2017.
- DWP, [Uptake of backdated BSP and WPA under the Bereavement Benefits (Remedial) Order 2023](https://www.gov.uk/government/publications/bereavement-benefit-remedial-order-uptake-february-2023-to-november-2024) (July 2025).
- Issues: [#466](https://github.com/PolicyEngine/policyengine-uk/issues/466) (BSP formula), [#465](https://github.com/PolicyEngine/policyengine-uk/issues/465) (historical WPA).

[pa-2014-5]: https://www.legislation.gov.uk/ukpga/2014/19/part/5
[bsp-regs]: https://www.legislation.gov.uk/uksi/2017/410/contents
[uprating-2026]: https://www.legislation.gov.uk/uksi/2026/148/article/19
[sscba-39a]: https://www.legislation.gov.uk/ukpga/1992/4/section/39A
[bsp-ni-regs]: https://www.legislation.gov.uk/nisr/2019/181/2026-11-25
[bsp-start]: https://www.legislation.gov.uk/uksi/2017/297/article/3/made
[bsp-claims]: https://www.legislation.gov.uk/uksi/1987/1968/regulation/19
[bsp-remedial]: https://www.legislation.gov.uk/uksi/2023/134/contents/made
[bsp-remedial-claims]: https://www.legislation.gov.uk/uksi/2023/134/article/3/made
[bsp-tax]: https://www.legislation.gov.uk/ukpga/2003/1/section/677
[bsp-uc-income]: https://www.legislation.gov.uk/uksi/2013/376/regulation/66
[bsp-pc-income]: https://www.legislation.gov.uk/uksi/2002/1792/regulation/15
[bsp-welsh-income]: https://www.gov.wales/sites/default/files/publications/2023-04/atisn17333doc1.pdf#page=7
[bsp-uc-cap]: https://www.legislation.gov.uk/uksi/2013/376/regulation/80
[bsp-hb-cap]: https://www.legislation.gov.uk/uksi/2006/213/regulation/75C
[bsp-uc-capital]: https://www.legislation.gov.uk/uksi/2013/376/schedule/10/paragraph/20
[bsp-oxford]: https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/4
