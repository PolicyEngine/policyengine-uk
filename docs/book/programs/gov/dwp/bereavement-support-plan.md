# Bereavement support: BSP formula and historical WPA

```{warning}
**Partial financial calculation; reported by default.** PolicyEngine UK
preserves all reported BSP cash and can add explicitly disjoint calculated
payments for one independently qualified award. See the
[BSP calculation contract](bsp-calculation.md) for the current inputs, rates
and limits. Widowed Parent's Allowance (WPA) is reported by default too, and can
be [worked out from entered facts](#phase-2-historical-wpa). Automatic
eligibility and population mapping remain unimplemented. This page retains the
broader proposed extension, tracking
[#466](https://github.com/PolicyEngine/policyengine-uk/issues/466) and
[#465](https://github.com/PolicyEngine/policyengine-uk/issues/465).
The data notes cover both the
Enhanced FRS (policyengine-uk-data, which policyengine-uk's own tests
still pin at 1.58.1) and Microcosm UK, which replaced it as the certified
default UK dataset in policyengine.py 6.10.0 (21 October 2026).
```

## What's currently modelled

Reported cash remains the default, with an explicitly disjoint opt-in addition:

```python
class bsp(Variable):
    value_type = float
    entity = Person
    label = "Bereavement Support Payment"
    definition_period = YEAR
    unit = GBP

    adds = ["bsp_reported", "bsp_calculated"]
```

That means:

- Rate reforms can use the explicit calculated-award surface.
- Default population results still rely on reported cash; new bereavements are
  not automatically imputed or qualified.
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
  pension income for tax credits, where the model ignores the first £300 a
  year of its pension, investment and property income together (the law also
  adds foreign and notional income to that total)
  ([SI 2002/2006 reg. 3](https://www.legislation.gov.uk/uksi/2002/2006/regulation/3)
  and [reg. 5(1)(a)](https://www.legislation.gov.uk/uksi/2002/2006/regulation/5)),
  Income Support income less £10 a week
  ([IS Regulations 1987 Sch. 9 para. 16(h)](https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/16)),
  Housing Benefit income less £15 a week (less £10 on the
  savings-credit-only route below)
  ([HB Regulations 2006 Sch. 5 para. 16](https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/16);
  [HB (SPC) Regulations 2006 Sch. 5 para. 7](https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/7)),
  a welfare benefit for the benefit cap and an overlapping benefit for Carer's Allowance and Carer Support
  Payment. The model counts it less £15 a week for each applicant or partner
  who gets it in Council Tax Reduction too: in the English, Scottish and
  Welsh pension-age schemes, in the general income rules of the five English
  council schemes, in the Welsh working-age scheme for applicants without
  Universal Credit and in Scotland's working-age scheme before April 2022.
  Before April 2022 Scotland took the £15 off only for applicants without
  Universal Credit; the model also applies it to those years' Universal
  Credit claims
  ([SSI 2012/303 reg. 26](https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31)
  and [Sch. 4 para. 20](https://www.legislation.gov.uk/ssi/2012/303/schedule/4/paragraph/20/2022-03-31)).
  The pension-age savings-credit-only route counts it less £10, through
  Pension Credit's figure. For working-age applicants without Universal
  Credit, Wales also disregards income tax paid on the allowance. From
  April 2022 Scotland's working-age scheme counts it in full and takes up to
  £15 for each recipient from the total of unearned income, tariff income
  and countable Universal Credit payments
  ([SSI 2021/249 reg. 57(1)(b)(vi) and (4)](https://www.legislation.gov.uk/ssi/2021/249/regulation/57);
  [WSI 2013/3029 Sch. 6 para. 17](https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/17),
  [Sch. 9 para. 4](https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/4)
  and [para. 21](https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/21)).
  For working-age applicants with Universal Credit, the model counts it in
  full in Wales and in the five English council schemes it holds (Merton,
  Kingston upon Thames, Newham and Westminster, and Oxford from April
  2026). For working-age applicants in other English councils, the model
  uses the reported reduction in place of a local income assessment. It caps
  the report at the claimant's share of the bill only when that share is
  below the full bill, another claim in the household receives a positive
  simulated reduction, and the model flags no one counted in the share as a
  possible excluded student. The model also counts WPA in a
  non-dependant's gross income for the Housing Benefit non-dependant
  deduction and the English pension-age, Scottish and Welsh Council Tax
  Reduction ones, but not in the five English council schemes. WPA ends at
  State Pension age or when the recipient marries or forms a new civil or
  cohabiting partnership, and is not paid while the recipient lives with
  someone as a couple ([SSCBA 1992 s. 39A(4) to (5)][sscba-39a]).
  Pension Credit's qualifying age is women's State Pension age
  ([State Pension Credit Act 2002 s. 1(6)](https://www.legislation.gov.uk/ukpga/2002/16/section/1)),
  so until December 2018 a widower between that age and 65 could get both,
  and Pension Credit counts WPA less £10 a week
  ([State Pension Credit Regulations 2002 Sch. IV para. 7](https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV/paragraph/7)).
  Since then no one can get both, but the model still counts a reported
  award in Pension Credit, less £10 a week, and uses that Pension Credit
  figure in Housing Benefit and Council Tax Reduction for a
  savings-credit-only award. Older datasets still put it in `bsp_reported`;
  Microcosm #1383 separates amounts matching its positive WPA rate rule,
  while retaining unclassified off-rate amounts in BSP.

## Proposed scope

### Phase 1: rule-based BSP formula

The explicit financial subset is now implemented as described in the
[BSP calculation contract](bsp-calculation.md). The design below records the
broader original proposal, not the current API or an automatic entitlement
engine; its normal-schedule 0–12 approximation does not cap actual cash-year
receipts under the implemented lifetime-history guard.

The BSP under the [Pensions Act 2014, Part 5][pa-2014-5] and the
[Bereavement Support Payment Regulations 2017][bsp-regs] (SI 2017/410)
pays:

- A **lump sum** of either £2,500 (standard rate) or £3,500 (higher
  rate), paid only if the claim is made within 12 months of the death,
  with the special cohabiting-partner window below
  ([SI 2017/410 reg. 3(2) and (5)][bsp-reg-3]).
- Up to **18 monthly payments** of £100 (standard) or £350 (higher), all
  18 only if the claim is made within 3 months of the death, except for
  the special cohabiting-partner windows below
  ([SI 2017/410 reg. 2](https://www.legislation.gov.uk/uksi/2017/410/regulation/2);
  [GOV.UK](https://www.gov.uk/bereavement-support-payment/what-youll-get)).
  These payments cover deaths on or after 6 April 2017, when Pensions
  Act 2014 s. 30 came fully into force. Someone who reaches State
  Pension age within the payment period may get fewer.

The higher rate applies if the claimant was pregnant or entitled to
Child Benefit when the partner died, or later became entitled to Child
Benefit for a child who lived with them or the partner immediately
before the death (SI 2017/410 reg 4). The
[Bereavement Benefits (Remedial) Order 2023](https://www.legislation.gov.uk/uksi/2023/134/contents)
(SI 2023/134) extended BSP and WPA to cohabiting partners with
children, with effect back to 30 August 2018, after the Supreme Court's
2018 McLaughlin judgment (on WPA) and the High Court's 2020 Jackson
judgment (on BSP). The Order came into force on **9 February 2023**,
the day after it was made
([art. 1(2)](https://www.legislation.gov.uk/uksi/2023/134/article/1/made)).
For cohabiting partners entitled as a result of that Order:

- If the partner died from **30 August 2018 to 8 February 2023**, a claim
  within 12 months of 9 February 2023 qualifies for the initial payment
  and the full 18-month period starting on that date. A later claim,
  made no more than three months after the date that 18-month period
  finishes, starts the period three months before the claim. It still
  finishes at the end of the 18-month period beginning with 9 February
  2023 ([reg. 2(4) to (6)](https://www.legislation.gov.uk/uksi/2017/410/regulation/2);
  [reg. 3(2)(b)][bsp-reg-3]).
- If the partner died from **6 April 2017 to 29 August 2018**, there is no
  initial payment. For a claim within 12 months of 9 February 2023,
  the period starts on that date and lasts 18 months less the number
  of monthly recurrences of the day of death after the death through
  29 August 2018.
  For a claim more than 12 but no more than 21 months after 9 February
  2023, use the shorter of that period and 21 months less the number
  of monthly recurrences of the 9th after 9 February 2023 through the
  claim date
  ([regs. 2(7) to (13)](https://www.legislation.gov.uk/uksi/2017/410/regulation/2);
  [reg. 3(2)][bsp-reg-3]).

To model this we need:

- `bsp_initial_payment_due` (Person, YEAR): a new input that is true
  only in the year the BSP claim is made after the partner's death, so
  the [single initial payment](https://www.gov.uk/bereavement-support-payment/what-youll-get)
  is paid once. A flag for "bereaved in the last 18 months" would stay
  true across two consecutive annual periods and pay the lump sum twice.
- `bsp_higher_rate_eligible` (Person, YEAR): whether they were pregnant
  or entitled to Child Benefit when the partner died, or became entitled
  afterwards for a child who lived with them or the partner
  (SI 2017/410 reg 4).
- `bsp_months_remaining` (Person, YEAR): how many of the 18 monthly
  instalments fall within the simulation year (0 to 12). This is where
  the 18-month window belongs.

The BSP formula then becomes:

```
bsp = (
    lump_sum_amount * bsp_initial_payment_due
    + monthly_amount * bsp_months_remaining
)
```

An alternative is a single date-of-death (or claim-date) input from
which both the initial-payment year and the months in each year are
derived. Either way the lump sum is tied to one year only.

Both `lump_sum_amount` and `monthly_amount` parameter trees split on
`bsp_higher_rate_eligible` (£3,500 / £350 vs £2,500 / £100).

These parameters should be held flat, with no `uprating` key. BSP is
not uprated: the four amounts in [SI 2017/410 reg 3][bsp-reg-3] have
been £350, £3,500, £100 and £2,500 since April 2017, and the
[Social Security Benefits Up-rating Order 2026][uprating-2026]
(SI 2026/148), art 19, says each of them "remains unchanged".

### Phase 2: historical WPA

Widowed Parent's Allowance (under [Social Security Contributions and
Benefits Act 1992 s. 39A][sscba-39a]) is paid for deaths before 6 April
2017 (s. 39A(1)(a)), except where a woman's husband died before 9 April
2001 (s. 39A(1A)). The benefit:

- Continues while the survivor is entitled to Child Benefit for a
  qualifying child (or is pregnant) and is under State Pension age, and
  ends when the survivor marries or forms a new civil or cohabiting
  partnership ([s. 39A(4) to (4B)][sscba-39a]). It is not paid while
  the survivor lives with someone as a couple (s. 39A(5)).
- Is uprated each April (£156.65 a week from April 2026, SI 2026/148
  art 18).
- Was replaced by BSP for deaths from 6 April 2017.
- Has covered survivors who lived with the partner without being married
  or civil partners since the 2023 Remedial Order, but for no week before
  30 August 2018 ([SI 2023/134 art. 1(3)](https://www.legislation.gov.uk/uksi/2023/134/article/1)).

`widowed_parents_allowance` pays `widowed_parents_allowance_reported` by
default. To have the model work out the award, set
`widowed_parents_allowance_use_assessed_award` to `true` and enter these facts
for the person. The calculated award then replaces the reported amount, even
when it is zero; the model never adds the two. No dataset supplies the facts, so
population results use reported amounts.

| Input, after `widowed_parents_allowance_assessed_` | Meaning | Default |
| --- | --- | --- |
| `partner_death_date` | The date the partner died. | none, which pays nothing |
| `partner_unmarried` | The two lived together without being married or civil partners. | `false` |
| `conditions_met` | The child, State Pension age, new partner, claim and first National Insurance contribution conditions are met in the weeks entered. | `false` |
| `payable_weeks` | Weeks in the model year for which the allowance is due. | `0` |
| `contribution_share` | The partner's qualifying years as a share of those needed for the full rate. | `1` |
| `weekly_additional_pension` | Any weekly additional State Pension paid on top. | `0` |

The award is the payable weeks times the weekly rate, where the weekly rate is
`gov.dwp.wpa.rate` times the contribution share, plus the additional pension.
Under a 25% share only the additional pension is paid
([SI 1979/642 reg. 6](https://www.legislation.gov.uk/uksi/1979/642/regulation/6)).
The model tests the date of death against the two limits above. It drops weeks
before the death and, for an unmarried survivor, weeks before 30 August 2018, so
it counts 31 whole weeks in 2018-19 at most. It counts a week in the year the
allowance is due for, not the year DWP paid arrears.

Enter the payable weeks for each year: a year with no number of its own pays
nothing, because the child may have grown up. The other facts keep their latest
earlier value.

For example, a parent whose husband died on 10 May 2016 with a full National
Insurance record gets 52 × £156.65 = £8,145.80 in 2026-27.

The model doesn't work out the conditions behind `conditions_met` from the rest
of the household. It doesn't settle which of two survivors is entitled, add the
old increases for children, round the weekly rate to the penny, or take the
allowance off another contributory benefit, apart from Carer's Allowance and
Carer Support Payment.

WPA is closed to deaths from 6 April 2017, but new claims for earlier
deaths are still possible
([GOV.UK](https://www.gov.uk/widowed-parents-allowance)): the 2023 Remedial Order brought about 3,400
successful WPA claims from cohabiting partners between February 2023 and
November 2024
([DWP, July 2025](https://www.gov.uk/government/publications/bereavement-benefit-remedial-order-uptake-february-2023-to-november-2024)).
Existing awards continue while the surviving parent is entitled to Child
Benefit and under State Pension age, so some recipients remain. In
older datasets they sit inside `bsp_reported` (see above), so the
model treats them as BSP. They count in household net income, but not
in income tax or the means-test rules that read WPA. Datasets that fill
`widowed_parents_allowance_reported` distinguish those reported amounts
from BSP.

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
- The 2023 Remedial Order extended BSP to cohabiting partners, with
  effect from 30 August 2018. Eligibility should not require marriage or
  civil partnership where the survivor was pregnant or entitled to Child
  Benefit (Pensions Act 2014 s. 30(1)(aa)), for deaths on or after
  6 April 2017; for deaths before 30 August 2018 the monthly payments
  are cut as in SI 2017/410 reg 2(7) to (11).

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
[bsp-reg-3]: https://www.legislation.gov.uk/uksi/2017/410/regulation/3
[uprating-2026]: https://www.legislation.gov.uk/uksi/2026/148/article/19
[sscba-39a]: https://www.legislation.gov.uk/ukpga/1992/4/section/39A
