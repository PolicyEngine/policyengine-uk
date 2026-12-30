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

For CSP, annual net earnings are spread evenly over 52 weeks. Constant-through-year
inputs match the weekly comparison; varying earnings may not. Originally,
regulation 14 assessed that award week's earnings. From 16 November 2025 it
assesses the immediately preceding award week. Annual inputs cannot distinguish
those weeks or reproduce all pay-period and averaging cases in schedule 2.

The shared reader approximates employment tax using PAYE on pay alone with a
standard code, rather than actual withholding. It does not represent all
statutory care-charge deductions and disregards. Reusing it does not certify
that every schedule 2 calculation is implemented.

In Great Britain the model deducts qualifying care charges once, after tax,
National Insurance and pension deductions. It uses up to half of net pay
first, then up to half of net profit. Regulations [10(3)(b)](https://www.legislation.gov.uk/uksi/1996/2745/regulation/10)
and [13(3)(b)](https://www.legislation.gov.uk/uksi/1996/2745/regulation/13)
set separate caps. The input gives one total, so using pay first is a model
assumption. The model excludes Northern Ireland from this deduction.

## How Carer's Allowance differs

The Carer's Allowance earnings test and its Budget 2026 taper spread net
pay over 52 weeks and multiply net trading profit by seven divided by the
days in the tax year. The tax year stands in for the business assessment
period in [DWP Decision Makers Guide chapter 15](https://assets.publishing.service.gov.uk/media/69a04ed307d7bff3604d6dc3/dmgch15.pdf)
(paragraphs 15473, 15492–15494 and 15533). A year beginning on 6 April has
366 days when the following February has 29 days, as in 2023–24 and
2027–28. Other years, including 2024–25, have 365 days.

The model assigns the employee pension deduction to pay and the rest of
the deduction to profit first. This treats personal premiums as business
deductions when both sources are present, since the inputs do not identify
which income funded them. The total contribution controls the deduction.
Any excess deduction against one source reduces the other. The model adds
the two weekly amounts before dropping a fraction of a penny. For example,
£4,000 of pay and £3,852.52 of profit in 2024–25 count as £150.80 a week.
The weekly test uses the separate amounts before they are stored as a yearly
total. It recalculates ordinary employee Class 1 contributions in higher
precision. If an input or a reform replaces the calculation, the test adds
the monthly contributions instead. It recovers annual pennies when dividing
them equally reproduces the stored monthly amounts. Pay alone can therefore
count for a penny a week more or less than the stored total divided by 52.

An annual net amount that is entered, or that a reform works out in its own
way, has no split between pay and profit. All of it is divided by 52, for
everyone in the simulation. A reform works it out in its own way when it
changes the formula, the people it applies to, what it adds up or its default
value, or neutralises it. A reform of a rate, an allowance or the earnings
limit keeps the split. CSP continues to use the annual amount throughout.

Dividing profit by the days of the year never makes a trader's weekly
earnings higher, so it never lowers a carer's own award before the couple
rule. What a couple receives can fall. Where both partners care for the same
person, one of them has the award. The model gives it to the partner with the
larger award and, between equal awards, to one with a reported award, then the
head, then the elder. A trader who now has an award can take the place of
their partner, and a State Pension or another overlapping benefit then comes
off it. The couple in the tests loses all of its £4,258.80 a year in this way.
A real couple could choose the other partner.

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
State decides only where they don't. The data don't record the election, so
the model takes the one that gives the larger award: of the otherwise eligible
partners, the one whose candidate award is larger has the entitlement. The
model's own awards differ only under the Budget 2026 Carer's Allowance
earnings taper; everywhere else each eligible partner has the same rate. An
award that an input supplies can differ in any year, and the election then
follows it. Where the awards are equal, the model prefers a reported
recipient. It then applies these preferences among the remaining candidates.

1. Prefer a claimant who can have the carer element in a paid Universal
   Credit award over a partner with the sole limited capability for work
   and work-related activity (LCWRA) element. For Carer's Allowance the
   same comparison applies when the partner is marked outside the claim.
   A claim with a nil award does not qualify. If
   overlapping benefits would cost this partner more of the carer benefit
   than Universal Credit gains, the preference doesn't apply. For example,
   £173.32 of Universal Credit doesn't justify losing £4,495.40 of allowance.
   For Carer's Allowance the comparison uses the payment calculation.
   A war widow's pension paid for 26 weeks can leave another 26 weeks
   payable. A full-year State Pension reduces a taper-only award by the
   share of the pension covering those weeks. Two partial periods with
   unknown dates retain the payment calculation's assumption of no
   overlapping war widow's pension.
2. Prefer a stated benefit-unit head. If the family has a child who could
   receive extended hours in England or the Childcare Offer for Wales and
   only the head meets the earnings threshold, prefer the other partner.
   In England from 2023-24 a qualifying absence from work or
   self-employment start-up period also satisfies this test.
3. Prefer the elder. At the same age, apply the childcare earnings preference
   again where a child could qualify.
4. Prefer a partner whose overlapping benefits leave some payment. Then
   prefer lower earnings, fewer hours worked and the household head, in
   that order. Listing order resolves any remaining tie.

These are modelling choices. An ineligible reported recipient or head cannot
displace an eligible partner. The caring-hours, earnings, age and take-up
conditions stay as they are.

Annual election calculations start in 2015-16, the first year covered by
the model's Carer's Allowance rates and age test. Earlier calculations
return zero for the modelled award and no UC carer element holder. These
defaults do not describe historical entitlement.

In 2030-31, the year the taper starts, the model makes one election using
annual awards calculated from the weeks before and under the taper.
This gives the same winner in each part with an award under the model's
non-negative taper. A partner below the earnings limit has the
full rate in both parts and the larger award over the year, so the couple
elect them for the whole year, even where the other partner's award under the
taper equals the full rate, as it does at a taper rate of zero. Where both
partners earn over the limit, neither has an award before the taper, and the
couple elect the one with the larger award under it. Either way one partner
has the award for the year, at any taper rate of zero or more. A
`carers_allowance_pre_couple_limit` that an input supplies carries no dates,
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

The election compares awards before overlapping benefits, so it doesn't always
maximise what the couple receive: it can choose a partner whose overlapping
benefits reduce CA or CSP to zero, where choosing the other partner would pay
something. If education transfers that award to a partner without an
overlapping benefit, both CSP paid and Scottish Carer Supplement can rise.
For example, in 2026-27, £4,500 of contributory ESA wipes out the first
partner's £4,495.40 CSP. The other partner gets £4,495.40 plus £608.40
supplement after transfer. The couple's pre-overlap amount stays the same.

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
barred partner a carer benefit: the model then picks between the partners as if
there were no bar.
A cached calculation is not treated as a supplied award. Where relationships
are known, supply the same-person flag and claimant/partner flags explicitly.

This restriction covers units with exactly two claimant/partner flags. It
does not identify care targets across benefit units, allocate awards to other
members, or settle malformed units with more than two partners. The model
still uses caring hours or reported receipt as a proxy for the cared-for
person's qualifying conditions, unless `cares_for_severely_disabled_person` is
false, which stops caring hours from qualifying.

When education transfers the same-person award, the model assumes the couple
choose to keep the new partner's CSP entitlement before overlap. Only that
partner can then have the UC carer element for that person. If that partner
gets the LCWRA element, neither gets the carer element (UC Regulations 2013
[regulation 29](https://www.legislation.gov.uk/uksi/2013/376/regulation/29)
and [SSCBA 1992 section 70](https://www.legislation.gov.uk/ukpga/1992/4/section/70)).
Outside these transfers the statutory coordination with another person's UC
carer element is a separate limitation: the UC election can still select a
different partner from the allowance election. Scottish Carer Supplement
remains separate from the CSP component and follows CSP actually payable.
