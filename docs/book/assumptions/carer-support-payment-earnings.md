# Carer Support Payment earnings

Carer Support Payment (CSP) has an earnings limit. Regulation 14 of the
[Carer's Assistance Regulations 2023](https://www.legislation.gov.uk/ssi/2023/302/regulation/14)
excludes a carer when the earnings counted for the relevant award week exceed
the limit. A reported Carer's Allowance award does not exempt them.

## Limits and penny fractions

CSP has its own Sunday effective dates, separate from Carer's Allowance:

| Effective date | Weekly limit |
| --- | ---: |
| 19 November 2023 | £139 |
| 7 April 2024 | £151 |
| 6 April 2025 | £196 |
| 5 April 2026 | £204 |

The limit is inclusive. [Schedule 2 paragraph 4](https://www.legislation.gov.uk/ssi/2023/302/schedule/2/paragraph/4)
handles a fractional penny in the individual's favour. At the final earnings
test, £204.005 a week counts as £204.00 and passes; £204.01 exceeds the £204
limit. The model compares annual earnings with the first excluded weekly
penny amount multiplied by 52, in the earnings array's numeric precision.
This applies the penny rule without an extra tolerance or rounding annual
earnings before converting them to a weekly amount.

## Annual earnings approximation

The model reuses `carers_allowance_earnings`, a Person-level annual amount in
pounds. It deducts modelled employment tax and primary Class 1 contributions,
notional tax and contributions on self-employment profits, and half the
individual's pension contributions. Partner and cared-for-person earnings do
not enter the carer's test. Employer pension contributions are not deducted.

Annual net earnings are spread evenly over 52 weeks. Constant-through-year
inputs match the weekly comparison; varying earnings may not. Originally,
regulation 14 assessed that award week's earnings. From 16 November 2025 it
assesses the immediately preceding award week. Annual inputs cannot distinguish
those weeks or reproduce all pay-period and averaging cases in schedule 2.

The shared reader approximates employment tax using PAYE on pay alone with a
standard code, rather than actual withholding. It does not represent all
statutory care-charge deductions and disregards. Reusing it does not certify
that every schedule 2 calculation is implemented.

## Coverage and other conditions

Raw parameter dates retain the statutory dates above. The existing annual
parameter conversion samples 30 April for a named fiscal year; the model's
2026 value therefore represents the £204 limit, rather than a claim that it
legally began on 1 January. CSP remains modelled from 2025, with the previous
Carer's Allowance route retained for Scotland in earlier model years. This
change does not extend coverage back to the 2023 pilot.

The existing caring-hours, reported-receipt and take-up conditions remain.
A [minimum age of 16](benefit-minimum-ages.md) also applies. The model takes the
cared-for person to get a qualifying benefit unless
`cares_for_severely_disabled_person` is false; a reported award still counts.
The full claim-status rules remain a gap.
[Regulation 13](https://www.legislation.gov.uk/ssi/2023/302/regulation/13) bars
people under 20 in full-time education that is not advanced, or in approved
training. The model applies the bar where
`is_barred_from_carer_support_payment_by_education` is supplied; it does not work
out from other inputs whether a course or an exception counts.
`ema_course_learning_hours` holds the hours that count for the Education
Maintenance Allowance, not the ones that regulation 13 counts. Earnings above
the limit remove
underlying CSP entitlement before the overlapping-benefit calculation. This
differs from an overlapping benefit reducing an otherwise entitled person's
payment to zero. The Scottish Carer Supplement is paid only when CSP is
payable. Caring hours and reported caring can still qualify a person for the
Universal Credit carer element, which does not apply this earnings limit.

## Shared earnings reader

The shared Carer’s Allowance earnings reader retains the age-conditioned Class 2
and Class 4 deductions from [PR #2444](https://github.com/PolicyEngine/policyengine-uk/pull/2444).
Natural trading-income cases cover exemption after State Pension age and Class 4
liability in the tax year that pensionable age is reached. The existing annual
approximation remains.

The reader takes the share of pension contributions to deduct from
`gov.dwp.carers_allowance.pension_contribution_deduction_rate`
([PR #2518](https://github.com/PolicyEngine/policyengine-uk/pull/2518)). A reform
to that parameter therefore changes both Carer's Allowance and CSP.

## Couples caring for the same person

[SSCBA 1992 section 70(7ZA)](https://www.legislation.gov.uk/ukpga/1992/4/section/70),
the [Northern Ireland counterpart, section 70(7ZA)](https://www.legislation.gov.uk/ukpga/1992/7/section/70),
and [CSP regulation 5(3)](https://www.legislation.gov.uk/ssi/2023/302/regulation/5)
restrict multiple relevant entitlements for the same cared-for person. The
model applies the allowance restriction to the claimant and partner when
`partners_care_for_same_severely_disabled_person` is true. It removes the
second candidate entitlement before reducing either payment for overlapping
benefits. A selected carer whose overlapping benefit removes the payment
still retains the underlying entitlement.

The couple jointly elect which of them has the entitlement; the Secretary of
State decides only where they don't. The data don't record the election. The
model assumes that a couple knows its best choice. It works out the couple's
taxes and benefits twice, once with each partner as the carer, and keeps the
larger total (`is_elected_couple_carer`). It does so in two cases:

- both partners could have the benefit;
- from 2016-17, one could have the benefit and the other cares but could not
  have it, because of their pay, say. The couple can then elect the other for
  the Universal Credit carer element alone, and nobody has the benefit. The
  model takes that choice only where Universal Credit is paid with the element.

Often no input says whether the two care for one person or for two.
`partners_care_for_same_severely_disabled_person` is then true only by default.
If they care for two people, one can have the benefit and the other the carer
element, and in law each could have both. So from 2016-17 the model gives such
a couple a third position: the benefit for one partner, by the larger award,
then a reported one, then the family head, then the elder, and the element for
whichever carer can have it. The couple keep that, and `is_elected_couple_carer`
is true for both of them, unless one of the elections leaves them with more. If
an input sets the variable to true, the rule for one person applies in full.

How the model compares them:

- The total is the family's part of household net income. It holds every
  benefit in `household_benefits` except public services: Universal Credit,
  the carer benefit left after overlapping benefits, Scottish Carer
  Supplement, contributory and income-related ESA, Pension Credit, Housing
  Benefit, Income Support, income-based JSA, tax credits, Council Tax
  Reduction and free childcare. Income tax, capital gains tax, student
  loan repayments and the TV licence come off.
- It leaves out what household net income leaves out, such as the Warm Home
  Discount and free school meals. Free childcare counts at what the
  government pays for it.
- A benefit that an input reports for one eligible partner stays with that
  partner, even where the other choice would pay more. The exception is a
  partner with a larger award before overlapping benefits, which only the
  earnings taper brings about. Then the couple choose.
- Two couples in one home each choose with the other couple's choice held at
  the fixed order below.
- A calculation at other pay, such as a marginal tax rate, makes the choice
  again.

The same choice decides who has the Universal Credit carer element. Where
neither partner has the carer benefit, only free childcare for working parents
turns on it, so the model tries both partners only where both care and a child
is under 5.

Totals within a penny of each other count as equal. A fixed order then decides:

1. the larger award over the year, before overlapping benefits;
2. a reported award (`carers_allowance_reported`), then a payment that another
   input supplies;
3. for the carer benefit, a stated benefit-unit head;
4. the elder;
5. a partner who earns too little for the extended childcare hours;
6. lower earnings, then fewer hours worked;
7. a stated head of the family, then of the household;
8. the first other entered fact that differs between the two.

The order in which people are listed never decides. These are modelling
choices. To state a couple's own choice, set `is_elected_couple_carer` to true
for one partner and false for the other, or to true for both for the third
position above. An ineligible reported recipient or
head cannot displace an eligible partner. The caring-hours, earnings, age and
take-up conditions stay as they are.

In 2030-31, the year the taper starts, the couple make one election for the
whole year, so one partner has every week of the award. If the couple elect a
partner who earns over the limit, nobody has the weeks before the taper. The
law restricts entitlement day by day, so a couple could elect one partner
before the taper and the other under it. The model doesn't try that.

A `carers_allowance_pre_couple_limit` that an input supplies carries no dates,
so the restriction keeps one partner's award for the whole year.
The parts of the year reach the payment as shares of the year:
`carers_allowance_pre_overlap` is the amount from
`carers_allowance_pre_couple_limit` that the restriction keeps, and
overlapping benefits come off for the share of the year in which the
restriction keeps it.

The shares describe an amount only where the model's own formulas calculate
it from the parts of the year and, for every member of the benefit unit, it
is the amount the parts give: within half a penny, and an award, however
small, exactly where the parts give one, since the couple restriction chooses
only among partners with an award. An amount that an input supplies, or that
a reform neutralizes or calculates with a formula of its own, carries no
dates, even where it equals the model's: a value cannot show where it came
from. So does an amount that a reform changes while keeping the formula, for
example by adding `defined_for`. A `carers_allowance_pre_couple_limit` of that
kind gets the couple restriction for the whole year, and the whole year's
overlapping benefits come off what the restriction keeps. A
`carers_allowance_pre_overlap` of that kind comes after the couple
restriction, so only the whole year's overlapping benefits come off it.
Either way, the payment starts from that value, and where the
`carers_allowance_pre_overlap` is of that kind, the payment doesn't read the
stage before it. A reform that changes only a variable's label, say, keeps
the parts of the year. The test of the formula covers the whole variable, so
a reform that wraps the formula to change one person's amount moves every
amount to the whole-year treatment. The model treats less than half a penny
for the year, which in practice is floating-point residue where an
overlapping benefit equals the award, as nil, and pays a penny.

An overlapping benefit can leave the elected partner no payment, and the
couple can still have more. In 2026-27, take a disabled head of 60 and a
partner of 70 with a State Pension of £11,500. If they elect the partner,
their Universal Credit can include both the head's LCWRA element and the
partner's carer element, but the State Pension cancels the partner's £4,495.40.
With a private pension of £4,000 as well, Universal Credit would come to only
£173. So the couple elect the head and have £19,781.40, not £15,459.32.

Giving up the benefit can also leave a couple with more. Universal Credit falls
by the whole of the benefit. So where the one partner who could have it gets
the LCWRA element, and so can't have the carer element, the couple gain the
carer element, £2,512.08 in 2026-27, by electing the other.

The existing same-person default remains: two qualifying reported awards, or
awards that caring hours and take-up cannot explain, indicate different care
targets. Directly supplied payment, pre-overlap or entitlement inputs remain
authoritative. The default reads candidate amounts and supplied inputs before
the couple restriction, so it does not depend on the final awards it limits.
The education bar on Carer Support Payment does not change the default, because
it does not show who is cared for. A reported award that only the bar ends still
counts as an award here. One that earnings, age or a supplied input ends does
not, whatever the education input says.
Where the partners care for the same person and the bar applies to one of them,
the couple's one award can go to the other. It does not where an input gives the
barred partner a carer benefit: the one entitlement then stays with them.
A cached calculation is not treated as a supplied award. Where relationships
are known, supply the same-person flag and claimant/partner flags explicitly.

This restriction covers units with exactly two claimant/partner flags. It
does not identify care targets across benefit units, allocate awards to other
members, or settle malformed units with more than two partners. The model
still uses caring hours or reported receipt as a proxy for the cared-for
person's qualifying conditions, unless `cares_for_severely_disabled_person` is
false, which stops caring hours from qualifying.

Where a partner has the carer benefit, and an input says that the two care for
the same person, only that partner can have the UC carer element. If a benefit is reported for a partner who gets the
LCWRA element, neither gets the carer element
(UC Regulations 2013
[regulation 29](https://www.legislation.gov.uk/uksi/2013/376/regulation/29)
and [SSCBA 1992 section 70](https://www.legislation.gov.uk/ukpga/1992/4/section/70)).
This holds from 2016-17, and also where education passes the award to the other
partner. Scottish Carer Supplement remains separate from the CSP component and
follows CSP actually payable.
