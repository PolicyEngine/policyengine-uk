# Working Tax Credit and Child Tax Credit

```{note}
Working Tax Credit (WTC) and Child Tax Credit (CTC) are **legacy benefits**.
They closed to new claims at various points from 2018 onwards and the
scheme stopped paying ongoing awards on **5 April 2025**. PolicyEngine
gates the entire tax credits computation behind
`gov.dwp.tax_credits.active`, which flips to `false` from 2025-04-06. This
page describes how WTC and CTC were modelled while the scheme was live.
```

WTC and CTC were jointly administered by HMRC (and historically DWP-routed
on legacy migrations). PolicyEngine UK groups them under
`gov.dwp.tax_credits` because the means-test logic is shared. The
combined household award is the variable `tax_credits`, which sums the
two with a minimum-payment floor:

```python
amount = wtc_pre_minimum + ctc_pre_minimum
tax_credits = where(amount < min_benefit, 0, amount)
```

Parameters live in `policyengine_uk/parameters/gov/dwp/tax_credits/` and
the formulas in `policyengine_uk/variables/gov/dwp/`.

## Working Tax Credit (WTC)

WTC was paid to working-age adults whose hours and income met the
eligibility test. PolicyEngine computes it via `wtc_entitlement`, which
is the **maximum WTC amount** minus the shared `tax_credits_reduction`
from the means test, gated by `would_claim_WTC` and by a reported award
(`is_WTC_eligible` needs a positive `working_tax_credit_reported`; an
award that a pupil of 16 to 19 reports in their own right doesn't count
for the parents). A
Universal Credit claim ends the award, unless every claimant has reached
the Pension Credit qualifying age. For 2023-24 and 2024-25, a
hand-entered family that reports Working Tax Credit counts as having made
no claim until you enter one: set `would_claim_uc` to true, or enter the
payment in `universal_credit_reported`. The same holds in a dataset that
leaves the answer out. It needs an award to keep: the hours that Working
Tax Credit asks for (30, or 16 from age 60, for a disabled worker, for a
lone parent, or in a couple with children who work 24 together), or a Child
Tax Credit report, and no earlier claim that ended the award. A claim before
2022 by a full-time student who couldn't get Universal Credit didn't end it:
enter `is_in_full_time_education` and `current_education` for that year. A worker or
partner whose disability shows only in a benefit counts as having claimed.
Elsewhere, in other years, and for a family that reports only Child Tax
Credit, `would_claim_uc` defaults to true, so set it to false in a
hand-entered household on tax credits.

### Elements (`gov.dwp.tax_credits.working_tax_credit.elements`)

| Element | Parameter | Notes |
|---------|-----------|-------|
| Basic | `basic.yaml` | Flat amount everyone meeting the hours test gets |
| Couple | `couple.yaml` | Couple addition |
| Lone parent | `lone_parent.yaml` | Lone-parent addition |
| 30-hour | `worker.yaml` | Awarded when one claimant works 30 hours, or a couple with children work 30 hours together and one works at least 16 |
| Disabled worker | `disabled.yaml` | |
| Severely disabled worker | `severely_disabled.yaml` | |
| Childcare cap | `childcare_1.yaml`, `childcare_2.yaml`, `childcare_coverage.yaml` | 70% of approved childcare costs up to the weekly cap (one or two-plus children) |

### Hours test

The `min_hours` tree (`min_hours/default.yaml`, `lower.yaml`,
`old_age.yaml`, `couple_with_children.yaml`) encodes the bands that gate
WTC eligibility — typically 30 hours/week for adults with no kids, 16 for
lone parents, with a lower band for workers aged 60 or over.

For the joint-claim rules from 6 April 2012, an individual's own age or
disability must qualify that individual's hours. Two childless workers cannot
pool 15 hours each to meet the ordinary 30-hour route, and a nonworking
partner cannot lend their age or disability to the worker. Parents can combine
24 hours, with at least one claimant working 16 hours. Hours worked by a
child or other dependant do not count towards that total. The `min_age` and
`min_age_without_children_or_disability` parameters provide the 16-year and
25-year thresholds; the existing `min_hours.old_age` parameter provides 60.
Native annual formula selection retains the earlier formula for a year whose
start precedes 6 April 2012; this change does not certify all earlier rules.

From 2015, a positive PIP, DLA, Attendance Allowance or Armed Forces
Independence Payment counts towards the worker’s own 16-hour route and
disability element. Scottish Adult and Child Disability Payments count from
9 December 2021 (first annual model year 2022). Enter the award on the worker
who receives it. Multiple awards give one disability element per worker.

[Regulation 9](https://www.legislation.gov.uk/uksi/2002/2005/regulation/9)
requires both a qualifying case and a disability that puts the person at a
disadvantage in getting a job. An award alone does not establish that fact.
The model assumes `meets_wtc_schedule_1` is true. Set it to false for a
worker who fails that test. Setting it to true alone cannot qualify a worker.
`is_disabled_for_benefits` remains a proxy for a qualifying case, including
where the model lacks the award or history needed to assess it. The model
uses annual awards and does not match award dates to weeks worked.

Parents need only one partner’s 16 hours where the other is
incapacitated, in hospital, in prison or a carer (regulation 4(1)).
`meets_wtc_childcare_partner_exception` reads the other partner's disability,
incapacity and carer awards; enter it directly for a stay in hospital or
prison. These inputs do not encode all regulation 9 or regulation 13 tests, or
the expected four-week and paid-work conditions.
The reported-award, migration, take-up and scheme-closure rules remain separate.

## Child Tax Credit (CTC)

CTC supported families with children regardless of whether anyone in the
benunit worked. PolicyEngine computes it via `ctc_entitlement`, gated by
`would_claim_CTC` and by a reported award (`is_CTC_eligible` needs a
positive `child_tax_credit_reported`). A Universal Credit claim ends the
award. A pupil or trainee of 16 to 19 who reports tax credits of their own
no longer counts as the parents' child (SI 2002/2007 regulation 3, rule 4).

### Elements (`gov.dwp.tax_credits.child_tax_credit.elements`)

| Element | Parameter |
|---------|-----------|
| Family | `family_element.yaml` (one amount, subject to the birth-date condition below) |
| Family, baby uplift to 5 April 2011 | `baby_addition.yaml` |
| Per qualifying child | `child_element.yaml` |
| Disabled child addition | `dis_child_element.yaml` |
| Severely disabled child addition | `severe_dis_child_element.yaml` |

### Family element birth-date condition

From 6 April 2017, the family element is included only if a claimant or
joint claimant is responsible for a qualifying child or qualifying young
person born **strictly before 6 April 2017**. A child born on that date
does not qualify. One qualifying child is enough for the single family
amount; an older adult or an excluded child cannot unlock it. The model
uses its existing CTC child/QYP responsibility mask, including its existing
looked-after-child and own-right-benefit approximations.

`CTC_family_element` applies this condition separately from the individual
child element's two-child limit. Its activation and cutoff parameters live
under `child_tax_credit/eligibility/`; reforming them does not change the
individual-element cutoff. The annual rate stays £545.
In 2015-16 and 2016-17, before the condition applies, the family element is
the flat amount. The activation parameter is false from 6 April 2003, when
CTC began; its 2015-01-01 entry anchors model coverage. Annual parameters
use the existing April sampling convention.

The rule reuses `birth_day`: a supplied valid `date_of_birth` must agree
with legal age on 6 October. A missing or zero date uses the existing
annual age and months-since-birthday fallback; `birth_year` is not a
replacement. Those conventions are not exact birth-date observations.
Explicit family-element and final-amount inputs retain the ordinary model
override contract and are not evidence of legal entitlement. Continuing
claim conditions and the April 2025 closure date are unchanged.

For 2003 to 2014 the family element is averaged over the fiscal year from
the first qualifying birth, with the baby rate to 5 April 2011. The other
Child Tax Credit elements and the income thresholds have no values before
2015, so the model does not calculate a whole award for those years.

### Two-child limit

Since April 2017 the child element has been restricted to the first two
qualifying children. The `child_count` parameter under
`child_tax_credit/limit/` encodes this, and `born_before` (6 April 2017,
Tax Credits Act 2002 s.9(3A)) sets which children it applies to: those
born before it are exempt, compared on `date_of_birth`. The exceptions
(multiple births, adoption, non-parental caring arrangements,
non-consensual conception and continuation) apply through person inputs
such as `child_limit_multiple_birth_exception`, which default to false.
`gov/contrib/two_child_limit/` holds reform options such as an age-based
exemption.

### Qualifying child tests

A child counts towards CTC if they are under 16, or under 20 and in
approved education or training and meet the qualifying-young-person
conditions. These tests are exposed as a family of `*_for_child_tax_credit`
variables (`is_child_for_child_tax_credit`,
`meets_qualifying_young_person_*_for_child_tax_credit`).

## When childcare ends

Under [regulation 14(3) and (4)](https://www.legislation.gov.uk/uksi/2002/2005/regulation/14),
childcare normally counts through the Saturday of the week containing
1 September after the child's 15th birthday. Use the 16th birthday for
a child with DLA, PIP, Armed Forces Independence Payment or certified
blindness. The Scottish provision covers Child Disability Payment from
6 April 2020. Adult Disability Payment alone does not extend childcare.

The model uses `is_disabled_for_benefits` as a fallback for each child.
Zero payment amounts alone can be defaults. If both PIP components have
assessment scores (including zero), or the child has a disability payment
above, the listed awards and `is_blind` decide. Unassessed PIP components
have a score of −1. Only these totals count, not points entered by activity.
Scores don't count against a child whose PIP or DLA only
a hospital stay stopped. Enter that stay, and name PIP in
`disability_benefit_stopped_by_hospital_stay`. For this test, enter it also
where the stay stopped only PIP mobility or the lowest rate of DLA care.
In a year in which PIP, DLA or Child Disability Payment became Adult
Disability Payment, enter the earlier benefit paid too. The model has no entry
for a blindness certificate that ended in the 28 weeks before the claim.

## Rounding by the day, the week and the penny

The parameters hold the annual rates in the regulations. From 2015-16 the
model works out a whole year's award as
[SI 2002/2008 regulations 7 to 9](https://www.legislation.gov.uk/uksi/2002/2008/regulation/7)
do:

- Each element's annual rate is divided by the 365 or 366 days in the tax
  year, rounded up to the penny and multiplied by the days. In 2024-25 the
  £3,455 child element is £9.47 a day, or £3,456.55.
- The model divides annual childcare charges by 52 and rounds the total up
  to a whole pound a week. Enter charges on each child who incurs them.
  For Working Tax Credit, enter each child's weekly charge times 52,
  even when care starts at birth or ends in September. Universal Credit,
  Tax-Free Childcare, Childcare Grant, Care to Learn, Housing Benefit and
  Council Tax Reduction read the same entry as actual spending. For a baby
  receiving £100 of care a week for 26 weeks, Working Tax Credit needs
  £5,200 and the other programmes need £2,600. No single entry gives both
  results in that year.
  A first charge counts from birth. An increase to existing
  charges counts if the rounded weekly total rises by at least £10
  ([SI 2002/2005, regulation 16](https://www.legislation.gov.uk/uksi/2002/2005/regulation/16)).
  For a smaller rise the model keeps both the previous charge and its limit,
  following [HMRC TCTM02660](https://www.gov.uk/hmrc-internal-manuals/tax-credits-technical-manual/tctm02660).
  The higher limit for two children then waits too: a period has one charge
  and one limit, and a rise below £10 starts no new period
  ([SI 2002/2008, regulation 7](https://www.legislation.gov.uk/uksi/2002/2008/regulation/7)).
  A rise of £10 or more counts from the Sunday of its week, or from 6 April
  if that is later. The model assumes it was reported within a month.
  By law a weekly charge must stay higher for four weeks. The model still
  counts a shorter rise from the birth, where an older child's care ends
  within four weeks.
  A total on the claimant alone uses the one-child cap even with two children.
  In 2024-25, £20,800 on the claimant gives £6,387.50. Entering £10,400
  on each of two eligible children gives £10,950.73.
  The year's costs are limited to a seventh of the weekly limit, rounded up to the
  penny, for each day. 70% of the lower is rounded up to the penny.
- The model sums claimant income components in double precision before
  rounding income and the reduction down to the penny.

From 2015-16 a qualifying child counts from the day of birth, assuming
responsibility and any necessary claim start that day. Enter a positive
`date_of_birth` or a positive, non-default `months_since_last_birthday`.
Age alone and default entries leave the start at 6 April. Months generated
in a full dataset also leave that start unchanged. An extracted household
carries those months as an entry, so a positive, non-default value can
move the start to the estimated birthday.
Use the date for a birth on 6 October. Enter age −1 for a child
born after that day in the tax year.

The model apportions income and thresholds by days when the maximum
changes. A birth can start the parent hours route, lone-parent element,
joint 30-hour element or childcare charges. A change to CTC alone leaves
the WTC period intact. For example, a first child born on 6 October 2016
brings 182 days at £7.62 plus £1.50 per day, or £1,659.84 before taper.
The minimum applies to the combined award after adding the periods.

Enter charges, disability facts and the specific child-limit exceptions
to calculate awards from birth. If you enter any WTC or CTC element or
maximum directly, even zero, the model counts every child of every family
in that home from 6 April for both credits and their income test. The same
applies to
an entered `is_CTC_child_limit_exception`, `is_CTC_child_element_included`,
`is_CTC_child_limit_own_exception`, `is_CTC_child_limit_exempt` or
`ctc_child_limit_position`. School leavers still have their usual end dates.
This convention can overstate an award when only part of the year qualifies.

Counting a first child from birth can reduce the award below £26 and end
support tied to receiving tax credits, such as a Cost of Living Payment.

Crossing the £26 minimum can bring Scottish Child Payment. The model also stops
Tax-Free Childcare once there is an award. By law a new award doesn't end it: a
valid declaration of eligibility for Tax-Free Childcare ends the tax credit award
([Childcare Payments Act 2014 section 30](https://www.legislation.gov.uk/ukpga/2014/28/section/30/2017-04-21)).
More tax credits can increase the benefit cap reduction.
For eligible Northern Ireland families, the supplementary payment replaces
the Housing Benefit lost to the cap.

## Shared means test

WTC tapers first above the lower threshold. The model uses £7,955 for
2024-25 under [regulation 7 as corrected](https://www.legislation.gov.uk/uksi/2002/2008/regulation/7/2024-04-16)
by [SI 2024/510](https://www.legislation.gov.uk/uksi/2024/510/made).
CTC tapers above the higher of its own threshold and the first income
that exhausts WTC before the minimum-payment test.

`tax_credits_applicable_income` is the claimant's and partner's income,
without the benefits the rules disregard and after their gross member pension
contributions and grossed-up Gift Aid
([SI 2002/2006 regulation 3(7)](https://www.legislation.gov.uk/uksi/2002/2006/regulation/3)).
Last year's income changes it where it is entered (see below). It is zero while
they receive Income Support, income-based JSA, income-related ESA or Pension
Credit. The disregard for pension, investment and property income is the
`means_test/non_earned_disregard.yaml` parameter. Awards below
`min_benefit` (£26 for the combined award) are paid as zero.

The income includes statutory sick pay in full, and statutory maternity and
paternity pay above £100 for each week it was paid
([SI 2002/2006 regulation 4(1)(g) and (h)](https://www.legislation.gov.uk/uksi/2002/2006/regulation/4)).
For pay calculated from employment and leave facts, the model uses the
weeks it paid in that tax year. For pay entered as an amount, enter the
weeks as `statutory_maternity_pay_weeks` and
`statutory_paternity_pay_weeks`. Without them the model assumes that every
week was paid at the flat rate, up to 39 weeks and 2 weeks. In a
household situation the pay and its weeks apply only to the year they are
entered for. In a dataset both carry to later years: when you enter pay for a
later year there, enter its weeks too, or -1 to have them estimated.

### Previous year's income

`tax_credits_current_year_income` is this year's income after the claimants'
grossed-up Gift Aid and gross member pension contributions (including relief
at source), whether or not last year's income is entered. Enter the donation as
`gift_aid`. For example, £160 at a basic rate of 20% reduces the income by £200.
Enter last year's income after both deductions for that year. If you supply
`tax_credits_current_year_income` directly, enter it after both deductions
too. The model uses that amount as entered.

The test compares the income of the tax year with that of the year before it
([Tax Credits Act 2002 section 7(3)](https://www.legislation.gov.uk/ukpga/2002/21/section/7)).
Enter the claimants' income for the previous year, worked out by the same
rules, as `tax_credits_previous_year_income`. `tax_credits_relevant_income` is
then:

| This year's income | Income used |
|--------------------|-------------|
| Higher by up to the rise disregard, or lower by up to the fall disregard | Previous year's |
| Higher by more | This year's less the rise disregard |
| Lower by more | This year's plus the fall disregard |

`means_test/income_rise_disregard.yaml` is £5,000 in 2015-16 and £2,500 from
2016-17. `means_test/income_fall_disregard.yaml` is £2,500
([SI 2002/2008 regulation 5](https://www.legislation.gov.uk/uksi/2002/2008/regulation/5)).
Without an entry the model uses this year's income alone. An entry applies to
the year it is made for and does not carry to later years.

A contributory Employment and Support Allowance award
[worked out from entered facts](contributory-esa-assessed-awards.md) counts in
this year's income. Without last year's income the model can't tell how much of
that award changes the income used, so the test keeps the reported allowance.

## One-off Covid-19 support payment

The [initial Treasury Direction](https://assets.publishing.service.gov.uk/media/606ee5ede90e076f4f581acd/WTC_Direction_060421.pdf#page=2)
provided a single £500 payment for a qualifying historical tax-credit claim.
On 2 March 2021, the claim needed a current non-nil WTC award, or nil WTC
together with non-nil CTC, subject to the direction's termination,
non-payability and fraud exclusions. A joint claim receives one payment,
not one per partner. The initial payment belongs to fiscal year 2021-22.

The [September 2021 extension](https://www.gov.uk/government/publications/further-treasury-direction-made-under-section-76-of-the-coronavirus-act-2020/treasury-direction-made-under-section-76-of-the-coronavirus-act-2020)
covers a qualifying final decision for a period including 2 March 2021 where
there was no entitlement under the initial direction. It retains specified
termination, disqualification and fraud restrictions. An extension payment
can belong to 2021-22 or 2022-23; it does not pay an initial recipient again.

PolicyEngine models this as `tax_credit_covid_support_payment`, separate from
ordinary WTC and CTC. Three annual benefit-unit inputs describe one historical
single or joint claim:

- `tax_credit_covid_support_payment_initial_eligible`: a verified qualifying
  claim under the initial direction, including all its legal conditions.
- `tax_credit_covid_support_payment_extension_eligible`: a verified qualifying
  final-decision claim under the extension, including no initial entitlement.
- `tax_credit_covid_support_payment_year`: the single fiscal payment year's
  start, either `2021` or `2022`; `0` means timing has not been established.

Both eligibility inputs default to `False`. Annual tax-credit receipts,
current eligibility and simulated WTC do not establish these historical facts.
Keep the same payment-year value in every requested model year: an initial
claim assigned `2021` pays £500 in 2021 and nothing in 2022, while an extension
assigned `2022` pays nothing in 2021 and £500 in 2022. Initial entitlement
prevents an extension payment even if both eligibility inputs are supplied.
The caller assigns each historical claim to one benefit unit once; the model
does not reconstruct intervening separations or new couples.

The separate cash enters household income and government spending once. It
stays outside ordinary tax-credit awards, taxable income and benefit
means-test income, consistent with [Finance Act 2021 section 31](https://www.legislation.gov.uk/ukpga/2021/26/section/31/enacted)
and [HMRC's historical guidance](https://www.gov.uk/guidance/new-one-off-500-payment-for-working-households-receiving-tax-credits).
The amount is not scaled by generic benefit-uprating reforms. The model does
not determine recovery or tax charges on wrongly received payments, change
supplied capital stocks, or model a payment-retention history or detailed
capital-disregard period.

We include this separate cash in modelled HBAI-style state support, following
[DWP's general inclusion of state support and acknowledgement of the payment](https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2022/households-below-average-income-series-quality-and-methodology-information-report-fye-2022#income-definition).
This is an inference about the income measure; it does not reproduce or verify
DWP's payment-specific survey imputation or weekly allocation.

## Scheme end

From `2025-04-06` onwards the `tax_credits` variable returns zero
unconditionally — the `active` parameter flips off and the formula
short-circuits with an empty array. The remaining caseload was migrated
to Universal Credit via the DWP/HMRC managed-migration programme
finalised on 5 April 2025.

The reported variables (`working_tax_credit_reported`,
`child_tax_credit_reported`) remain available for historical analysis,
and the take-up flags (`would_claim_WTC`, `would_claim_CTC`) follow
reported receipt in simulations built from data. In a hand-entered
household they are also true if it reports none of the seven means-tested
benefits (`claims_all_entitled_benefits`).

## References

- [Tax Credits Act 2002](https://www.legislation.gov.uk/ukpga/2002/21/contents) — primary statute.
- [The Working Tax Credit (Entitlement and Maximum Rate) Regulations 2002 (SI 2002/2005)](https://www.legislation.gov.uk/uksi/2002/2005/contents).
- [The Child Tax Credit Regulations 2002 (SI 2002/2007)](https://www.legislation.gov.uk/uksi/2002/2007/contents).
- HMRC, [Tax credits have ended](https://www.gov.uk/tax-credits-have-ended) — official end-of-scheme announcement.
- House of Commons Library, [Completing Universal Credit rollout (CBP-9984)](https://commonslibrary.parliament.uk/research-briefings/cbp-9984/) — managed-migration timeline.
- HMRC, [Child and Working Tax Credit statistics](https://www.gov.uk/government/collections/personal-tax-credits-statistics) — caseload and expenditure outturns used for calibration.
