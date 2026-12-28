# Child maintenance (partly modelled)

```{warning}
**Not a full award.** The model works out weekly Child Maintenance Service
(CMS) rates for 2026, with shared care, from assessed facts that the caller
supplies: see [Child Maintenance Service weekly
rates](../dwp/child-maintenance-service-basic-rate.md). It does not work out
an award from a household's own income, and the facts are unreported unless
someone enters them. This page sets out the wider scope, tracked in
[#669](https://github.com/PolicyEngine/policyengine-uk/issues/669).
```

## What the model does today

- `maintenance_income` holds child maintenance received. Datasets fill it
  from the Family Resources Survey child maintenance module.
- `spousal_maintenance_income` holds maintenance paid by a spouse, civil
  partner, former spouse or former civil partner, under a court order, an
  agreement or voluntarily
  ([#2572](https://github.com/PolicyEngine/policyengine-uk/issues/2572)).
  The means tests below count the whole input. Universal Credit counts only
  payments under a court order or maintenance agreement. Working-age Housing
  Benefit's £15 disregard covers payments by a former partner, including a
  former cohabiting partner outside this input. The pension-age rule names
  spouses, civil partners, former spouses and former civil partners
  ([UC reg. 66(1)(d)](https://www.legislation.gov.uk/uksi/2013/376/regulation/66);
  [HB Sch. 5 para. 47](https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/47);
  [HB (SPC) Sch. 5 para. 20](https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/20)).
  On the pension-age savings-credit-only route, the law adjusts Pension
  Credit's income for maintenance from a former partner or a parent of a
  child or young person in the family, except where that parent is the
  claimant or the claimant's partner. The model instead applies its
  paragraph 20 disregard to this pooled input
  ([HB (SPC) reg. 27(4)(c)(ii)](https://www.legislation.gov.uk/uksi/2006/214/regulation/27)).
- Both are added to `market_income`, `household_market_income` and
  `hbai_household_net_income`. `maintenance_expenses` (maintenance paid) is
  subtracted in `market_income` and `hbai_household_net_income`.
- `spousal_maintenance_income` counts as the claimant's or partner's income
  in these means tests:
  - Universal Credit unearned income
    ([UC Regulations 2013 reg. 66(1)(d)](https://www.legislation.gov.uk/uksi/2013/376/regulation/66));
  - Pension Credit income
    ([State Pension Credit Regulations 2002 reg. 15(5)(d)](https://www.legislation.gov.uk/uksi/2002/1792/regulation/15)),
    but not savings credit qualifying income
    ([reg. 9(f)](https://www.legislation.gov.uk/uksi/2002/1792/regulation/9));
  - Income Support income, in full, as a liable relative payment
    ([IS Regulations 1987 regs. 54 to 58](https://www.legislation.gov.uk/uksi/1987/1967/part/V/chapter/VII));
  - Housing Benefit income, less £15 a week where the family includes a child
    or young person
    ([HB Regulations 2006 Sch. 5 para. 47](https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/47);
    [HB (SPC) Regulations 2006 reg. 29(1)(o)](https://www.legislation.gov.uk/uksi/2006/214/regulation/29)
    and [Sch. 5 para. 20](https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/20));
  - Council Tax Reduction income, also less £15 a week where the family
    includes a child or young person
    ([SI 2012/2885 Sch. 5 para. 20](https://www.legislation.gov.uk/uksi/2012/2885/schedule/5/paragraph/20)
    sets this for pension-age applicants in England). From April 2022
    Scotland's working-age scheme does the same, with or without Universal
    Credit; before then it did so without Universal Credit, and the model
    also applies it to those years' Universal Credit claims. The Welsh
    scheme does the same for applicants without Universal Credit, where
    the condition is a family premium in the applicable amount
    ([SSI 2021/249 reg. 57(1)(d) and (6)](https://www.legislation.gov.uk/ssi/2021/249/regulation/57);
    [WSI 2013/3029 Sch. 6 para. 17](https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/17)
    and [Sch. 9 para. 49](https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/49)).
    In the Scottish and Welsh schemes the model treats the whole input as
    qualifying maintenance and uses its Council Tax Reduction child flag as
    a proxy for statutory family membership. Since April 2022 Scotland's
    working-age scheme has counted some looked-after children, and the flag
    counts them where `scottish_council_tax_reduction_child_placement` gives
    their placement.
    For working-age applicants with Universal Credit, the model counts it
    in full in the five English council schemes it holds and in Wales:
    Wales, Merton, Kingston upon Thames, Newham and Westminster count it
    through the Universal Credit income figure, and Oxford, from April
    2025, as other unearned income under its Appendix 3. For working-age
    applicants without Universal Credit in Wales, Merton, Kingston upon
    Thames, Newham and Westminster, and for Oxford's working-age applicants
    with Universal Credit before April 2025, the model disregards up to £15 a
    week of spousal maintenance where the family includes a child or young
    person. For Oxford's working-age applicants without Universal Credit it
    disregards up to £15 a week whether or not there is a child, as the
    council's Appendix 5 does. For working-age applicants in
    other English councils, the model uses the reported reduction in place
    of a local income assessment. It caps the report at the claimant's share
    of the bill only when that share is below the full bill and another
    family liable for the bill comes under a scheme that the model
    simulates, whatever that family gets. If someone counted in the share
    may be an excluded student, it does so only when the household's
    reductions together exceed the bill.
- `maintenance_income` counts in none of those, except on Oxford City
  Council's working-age Council Tax Reduction route for Universal Credit
  applicants from April 2025.
- Both count towards the Childcare Offer for Wales income limit
  ([Welsh Government, Assessing parents' income, question 9](https://www.gov.wales/sites/default/files/publications/2023-04/atisn17333doc1.pdf#page=7);
  [guidance for local authorities, para. 69](https://www.gov.wales/sites/default/files/publications/2026-04/childcare-offer-for-wales-guidance-for-local-authorities-april-2026-english_0.pdf#page=18)).
  Both also count in a non-dependant's gross income for the Housing Benefit
  non-dependant deduction, and for the Council Tax Reduction one in the
  English pension-age, Scottish and Welsh schemes; the five English council
  schemes count only spousal maintenance there. Neither the Housing Benefit
  list nor the English pension-age list of non-dependant income disregards
  covers maintenance
  ([HB Regulations 2006 reg. 74(9)](https://www.legislation.gov.uk/uksi/2006/213/regulation/74);
  [SI 2012/2885 Sch. 1 para. 8(9)](https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8)).
- `child_maintenance_service_basic_rate_weekly_component` gives the basic-rate
  weekly amount for 2026, before shared care, from assessed facts the caller
  supplies. It is not a CMS award and does not enter household income; see
  [the basic-rate component](../dwp/child-maintenance-service-basic-rate.md).
- UC earned income does not net off maintenance paid.
- `uc_deductions` does cover child maintenance collected from a paying
  parent's UC award, but only in aggregate: it is part of the DWP deduction
  data the model draws from, not taken from `maintenance_expenses`. That data
  comes from the months under the 25% cap, when child maintenance counted
  towards the cap.

For **child** maintenance that is the right answer for UC:

- **Receiving parent:** child maintenance is not unearned income under
  [UC Regulations 2013 reg. 66(1)](https://www.legislation.gov.uk/uksi/2013/376/regulation/66),
  so it is fully disregarded.
- **Paying parent:** maintenance paid is not deducted, so the paying parent is
  means-tested on their full earnings.

The paying-parent side of this asymmetry is the work-incentive problem
described by the Centre for Social Justice in [*The Hidden Parent Poverty Trap:
Child Maintenance and Universal Credit*][csj]. The model reproduces UC's side
of it, because neither child maintenance variable reaches UC. It does not
reproduce the combined marginal rates, because `maintenance_expenses` is a
fixed input that does not rise with earnings.

## Scope

### Phases 1 and 2: separate the inputs and count spousal maintenance

Done in the engine by #2572. What remains is in the data: datasets that put
the FRS payments from an absent partner in `private_transfer_income` should
move them to `spousal_maintenance_income`
([policyengine-uk-data#627](https://github.com/PolicyEngine/policyengine-uk-data/issues/627);
[Microcosm UK](https://github.com/PolicyEngine/microcosm)). Datasets that do
not supply it keep today's results.

### Phase 3: model the CMS calculation

The rates and shared care below are in the engine for assessed cases in 2026,
under `gov/dwp/child_maintenance_service`. The default rate, variations, other
maintenance arrangements, nights in different bands for different children, the
split between carers and the step from a household's income to an assessment are
not.

Derive the CMS weekly amount when the inputs are available, from the paying
parent's gross weekly income
([GOV.UK](https://www.gov.uk/how-child-maintenance-is-worked-out);
[Child Support Act 1991 Sch. 1](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1)):

| Paying parent's gross weekly income | Rate | Weekly amount |
|---|---|---|
| Below £7 even with prescribed benefits added, or any income for a parent in a prescribed group such as children and prisoners ([reg. 45](https://www.legislation.gov.uk/uksi/2012/2677/regulation/45)). This comes before every other row | Nil | £0 |
| Any, if the parent's partner also has a maintenance calculation in force as a paying parent and either of them receives a prescribed income-related benefit ([Sch. 1 para. 4(2)](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/4) and reg. 44(3)). This comes before the row below, but after the nil rate | Half the flat rate | £3.50 |
| £7 to £100, or receiving a prescribed benefit, pension or allowance, where neither row above applies | Flat | £7 |
| £100.01 to £199.99 | Reduced | Formula |
| £200 to £3,000 | Basic | 12% / 16% / 19% of income up to £800 for 1 / 2 / 3+ children, then 9% / 12% / 15% of income from £800 to £3,000 |
| Above £3,000 | Basic, capped | Income above £3,000 is ignored; the receiving parent can apply to the courts |
| Not enough information | Default | £39 / £51 / £64 ([SI 2012/2677 reg. 49](https://www.legislation.gov.uk/uksi/2012/2677/regulation/49); GOV.UK's guide shows £38 for one child) |

In the engine, the route `FLAT_RATE_BENEFIT` (£7) applies only where neither
the nil rate nor the half rate for a partner who also pays applies. A paying
parent with two qualifying children who gets a benefit in regulation 44(2),
and whose partner also has a calculation in force, pays £3.50, not £7.

The prescribed benefits, pensions and allowances, including the cases where
receipt by the paying parent's partner qualifies, are listed in
[SI 2012/2677 reg. 44](https://www.legislation.gov.uk/uksi/2012/2677/regulation/44)
under [Child Support Act 1991 Sch. 1 para. 4](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/4).

Then:

- **Shared care:** for the basic and reduced rates, the amount payable to
  each carer falls by 1/7 where a child spends 52 to 103 nights a year with
  the paying parent, 2/7 for 104 to 155, 3/7 for 156 to 174 and 1/2 for 175
  or more; where one carer looks after more than one qualifying child, the
  fractions for those children are added and divided by the number of them
  (para. 7(5)). It then falls
  by a further £7 a week for each child with 175 or more nights, but not
  below £7 a week in total (Sch. 1 para. 7). Where the flat rate applies
  because the paying parent or their partner gets a prescribed benefit
  (para. 4(1)(b) or (c) or 4(2)), 52 or more nights with a child makes the
  amount payable to that child's carer nil (para. 8).
- **Other children:** an adjustment applies for other children living with
  the paying parent.

The income bands are fixed in legislation, not uprated each year.

Phase 3 is optional for UC analysis, which needs only Phases 1 and 2. It
allows reforms to the CMS rates or bands to be scored.

## Implementation outline

This outline came before the engine work. The parameters and variables in use
are under `gov/dwp/child_maintenance_service`, not `gov/cms`.

### Parameters under `gov/cms/`

The £200, £800 and £3,000 limits, the basic rates and the reductions for other
children are already under `gov/dwp/child_maintenance_service/basic_rate/`.

- `income_bands/`: the £7, £100, £200, £800 and £3,000 limits.
- `rate/flat.yaml`, `rate/default/` and `rate/basic/` (12/16/19% and
  9/12/15%).
- `rate/reduced/`: the reduced-rate formula.
- `shared_care/`: the night bands and fractions.

### Variables under `variables/gov/cms/`

- `child_maintenance_gross_weekly_income` (Person)
- `child_maintenance_obligation_pre_shared_care` (Person)
- `child_maintenance_shared_care_reduction` (Person)
- `child_maintenance_paid_cms_basis` (Person, derived award)

## Data needs

- **FRS** records maintenance received and paid at person level. Phase 1
  needs a check of how far its source items separate child maintenance
  from spousal maintenance.
- **DWP [Child Maintenance Service statistics][cms-stats]** (quarterly, latest
  data to June 2026) give the CMS caseload and amounts. They support checking
  the new inputs, bearing in mind that many families use private
  ("family-based") arrangements outside the CMS.

## References

- Centre for Social Justice, [The Hidden Parent Poverty Trap: Child
  Maintenance and Universal Credit][csj].
- GOV.UK, [How child maintenance is worked out](https://www.gov.uk/how-child-maintenance-is-worked-out).
- [Child Support Act 1991](https://www.legislation.gov.uk/ukpga/1991/48/contents) and [Schedule 1](https://www.legislation.gov.uk/ukpga/1991/48/schedule/1).
- [The Child Support Maintenance Calculation Regulations 2012 (SI 2012/2677)](https://www.legislation.gov.uk/uksi/2012/2677/contents).
- [The Universal Credit Regulations 2013, reg. 66](https://www.legislation.gov.uk/uksi/2013/376/regulation/66).
- DWP, [Child Maintenance Service statistics][cms-stats].

[csj]: https://www.centreforsocialjustice.org.uk/library/the-hidden-parent-poverty-trap-child-maintenance-and-universal-credit
[cms-stats]: https://www.gov.uk/government/collections/statistics-on-the-2012-statutory-child-maintenance-scheme
