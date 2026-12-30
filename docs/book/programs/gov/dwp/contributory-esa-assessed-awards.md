# Contributory Employment and Support Allowance worked out from entered facts

By default `esa_contrib` pays `esa_contrib_reported`, the amount a survey or a
user reports. To have the model work out the award instead, set
`esa_contrib_use_assessed_award` to `true` and enter the facts below. The
calculation only replaces the report for a complete year with the conditions
met. A missing condition or an incomplete set of weeks leaves the report in
place. A complete 52-week year with assessment weeks also leaves the report
in place where the family claims Universal Credit. No
dataset supplies these facts.

| Input | Meaning | Default |
| --- | --- | --- |
| `esa_contrib_use_assessed_award` | Work out the award. | `false` |
| `esa_contrib_assessed_conditions_met` | The person meets the National Insurance, capability, age and claim conditions. | `false` |
| `esa_contrib_assessed_support_group_weeks` | Whole weeks payable in the support group. | `0` |
| `esa_contrib_assessed_work_related_group_weeks` | Whole weeks payable after the assessment phase, outside the support group. | `0` |
| `esa_contrib_assessed_assessment_phase_weeks` | Whole weeks payable in the assessment phase. | `0` |
| `esa_contrib_assessed_weekly_pension` | Weekly pension payments that can reduce the award. | Omitted (`-1`) |

Enter weeks and the weekly pension for each year separately. An entry for an
earlier year doesn't count. Enter 52 weeks in one phase or group,
or 13 weeks of assessment followed by 39 in just one group. Extra weeks in
that last phase are capped at 52 weeks overall. For example, 60 support weeks
count as 52. Entering 40 weeks in each phase leaves the report unchanged.

Use a reported amount for a shorter award. The weeks do not identify which
monthly Universal Credit assessment periods or weekly benefit payments
overlap the award. A report without dates keeps the existing annual rules.
Do the same if the pension changes, a birthday changes the rate, or the
claimant has a protected rate. A positive report takes precedence if there
is pension income, an assessment at age 24 or 25, or work-related activity
from 2017 onwards. Without a report the calculation assumes a constant
weekly pension, the age on 6 October and no protection.

Where the family claims Universal Credit, both partners keep their reported
awards if either meets the conditions and enters a complete 52-week year
including assessment weeks. Incomplete weeks alone do not affect the other
partner's award. Universal Credit takes over the decision on limited capability only
from the fourth monthly assessment period (SI 2013/376 regulation 28 and SI
2013/381 regulation 35(9)(a)). The health elements, the work allowance and the
exemption from the benefit cap then start part-way through the year, and the model
works them out for whole years. `would_claim_uc` is `true` unless you change it.
Set it to `false` for a family that doesn't claim, and the award is worked out.

If the weekly pension is missing for the year, the model assumes zero unless
`private_pension_income` exceeds £85 × 52. Above that limit it keeps the
reported award. Enter zero explicitly if none of the pension counts.
The report also stands if the person receives Widowed Parent's Allowance
or Maternity Allowance that year. The model cannot work out the overlap.

Count the 365 days across years
for the same pair of contribution years. Leave out days in the support group,
other days entitled to the support component and assessment days immediately
followed by either. For example, 13 assessment weeks followed immediately by
the support group leave all 52 later work-related weeks available. In 2025-26
that is £4,786.60 at £92.05 a week. Entering only 39 weeks leaves the report in place.
A new period can start if both contribution conditions are met again and the
second condition uses a pair including a year later than the previous pair's
last year (Welfare Reform Act 2007 section 1A(3) and (5)).

## An example

In 2025-26 a person of 50 is in the support group all year and has a pension of
£105 a week. The rate is £92.05 + £48.50 = £140.55. Half of the pension above
£85 comes off: £10.00. The award is £130.55 × 52 = £6,788.60. It is taxable, and
Universal Credit counts all of it.

For this single English council tenant with £12,000 annual rent and no other
income, enter **both** pension amounts on the person:

- `esa_contrib_assessed_weekly_pension` = £105 for the ESA deduction.
- `private_pension_income` = £105 × 52 = £5,460 for Universal Credit and tax.

Neither input fills in the other. The payments that count can differ.
Universal Credit is £12,000 + 12 × (£400.14 + £423.27) − £6,788.60 − £5,460
= £9,632.32. Leaving out the annual pension gives £15,092.32.

## What the award tells other benefits

A large pension can reduce the payment to nil. The person is still entitled to
the allowance and still has limited capability for work, so keep
`esa_contrib_assessed_conditions_met` at `true` and enter the weeks. A calculated award rules out Income Support and the childcare schemes
still count the parent as unable to work.

When disability payments stop in hospital, the model keeps the report for
the support group and, before 2017, for every group. Housing Benefit lacks
the support component and enhanced disability premium that would replace
the disability premium for a support-group patient.

Council Tax Reduction for working-age people in Scotland and Wales adds one
component to the applicable amount for the weeks in a group: £48.50 a week for the
support group and £36.55 for the work-related group in 2025-26. The support group
also brings the enhanced disability premium. An applicant with an award gets no
disability premium, in the assessment phase either (SSI 2021/249 Schedule 1
paragraphs 12, 14 and 18 to 24; WSI 2013/3029 Schedule 7 paragraphs 10, 12 and 18
to 24). For a Scottish family on Universal Credit since 2022–23, either
partner's group counts and the higher component applies. A Welsh family on
Universal Credit has the Universal Credit maximum amount instead.

A single
tenant of 50 in Scotland with a disability premium has an applicable amount
of £92.05 + £48.50 + £21.20 = £161.75 a week in 2025-26. The award of £140.55
is below it, so £1,500 of council tax is reduced in full. Where only the
applicant's partner has the award, a disability premium that is due stays and
no component is added. If none is due, the component is added alone. A couple
chooses who applies, so name the applicant with
`is_council_tax_reduction_applicant` if it is known. In Merton, Newham and Kingston
upon Thames a paid award's group decides the component.

A positive calculated or reported payment excludes an otherwise qualifying
young person for the year from Child Benefit and the child amounts of
Universal Credit and Pension Credit. A nil payment alone does not.

Universal Credit uses the group in a complete award. The support group gives
limited capability for work and work-related activity. The work-related
activity group gives limited capability for work and, through 2016-17, the
lower health element. The work allowance follows the decision. Set
`uc_limited_capability_for_WRA` or `uc_limited_capability_for_work` to
enter a different decision.

Tax credits include the payment in this year's income. Enter last year's income
as `tax_credits_previous_year_income`, and the income test compares the two
years (Tax Credits Act 2002 section 7(3)). For 2015-16 to 2024-25, if you leave
last year's income out, the model assumes it was this year's income without
the calculated ESA of either claimant. It ignores the first £5,000 of the
combined rise in 2015-16 and £2,500 from 2016-17. For example, in 2019-20
£14,200 of pay plus £3,801.20 of calculated ESA gives £15,501.20 of relevant
income. Enter last year's actual income if you know it.
An income you enter as `tax_credits_relevant_income` or
`tax_credits_applicable_income` is used as it stands. One you enter as
`tax_credits_current_year_income` is still compared with last year's income
where that is entered.

From 6 April 2026, a person newly qualifying for the support group without
protection also needs `uc_receives_new_claimant_health_element` set to
`true` on the benefit unit. Weeks alone cannot establish protection.
For a single English council tenant aged 50 with £12,000 rent, 52 support
weeks, no pension and no other income, ESA is £7,586.80 in 2026-27.
The new rate of £217.26 a month (£2,607.12 a year) gives £12,119.12 UC.
The default protected rate of £429.80 (£5,157.60 a year) gives £14,669.60.
Protection covers pre-2026 claimants, those meeting the severe conditions
criteria and those who are terminally ill (UC regulations 27, 27A and
[36](https://www.legislation.gov.uk/uksi/2013/376/regulation/36)).

## What the model leaves out

The calculation follows the Great Britain regulations. Northern Ireland has its
own, which have not been checked, so enter a reported award there.

The model doesn't test the contribution or capability conditions, and doesn't
work out part weeks, sanctions, or the rules for hospital and prison. From April
2017 it pays no work-related activity component, so it leaves out people who
kept that component after 3 April 2017. In 2017-18 the support component is £36.55
a week for a claim from before 3 April 2017 and £36.20 for a later one. The model
takes a year with assessment weeks as a later claim and one without as an earlier
claim. Report the award if that is wrong.

For claimants under 25 in the work-related group in 2017-18, the calculation
uses the rate from 23 June. Report the award if earlier weeks need the lower
rate (SI 2017/204 regulation 3 and SI 2017/581 regulations 1 and 8).

It doesn't take off a councillor's allowance either. Permanent health insurance
payments count as pension payments, unless the employee paid more than half of
the premium, so include them in `esa_contrib_assessed_weekly_pension`.

Some facts need their own input:

- When the 365 counted days run out, limited capability for work can go on.
  Set `uc_limited_capability_for_work` if it does.
- Housing Benefit does not read the group for its main-phase personal allowance.
  Set `housing_benefit_has_main_phase_esa` for that. The £20 earnings disregard
  and the components for that phase are not modelled.
- An award reduced to nil does not bring the earnings disregards or the higher
  allowance for people under 25 that Council Tax Reduction gives with the
  allowance. For the permitted-work disregard, set
  `receives_limited_capability_for_work_credits`. A paid award brings that higher
  allowance in the assessment phase too, where by law it starts after it.

## Sources

- Universal Credit Regulations 2013, [regulation 66](https://www.legislation.gov.uk/uksi/2013/376/regulation/66) and [regulation 67](https://www.legislation.gov.uk/uksi/2013/376/regulation/67).
- Child Benefit (General) Regulations 2006, [regulation 8](https://www.legislation.gov.uk/uksi/2006/223/regulation/8), Universal Credit Regulations 2013, [regulation 5](https://www.legislation.gov.uk/uksi/2013/376/regulation/5) and State Pension Credit Regulations 2002, [regulation 4A](https://www.legislation.gov.uk/uksi/2002/1792/regulation/4A).
- Welfare Reform Act 2007, [section 1A](https://www.legislation.gov.uk/ukpga/2007/5/section/1A) and [section 2](https://www.legislation.gov.uk/ukpga/2007/5/section/2).
- Universal Credit Regulations 2013, [regulation 28](https://www.legislation.gov.uk/uksi/2013/376/regulation/28), [regulation 39](https://www.legislation.gov.uk/uksi/2013/376/regulation/39) and [regulation 40](https://www.legislation.gov.uk/uksi/2013/376/regulation/40).
- Universal Credit etc. (Decisions and Appeals) Regulations 2013, [regulation 35](https://www.legislation.gov.uk/uksi/2013/381/regulation/35).
- Council Tax Reduction (Scotland) Regulations 2021, [Schedule 1](https://www.legislation.gov.uk/ssi/2021/249/schedule/1), and 2012, [Schedule 1](https://www.legislation.gov.uk/ssi/2012/303/schedule/1/2021-04-01). Council Tax Reduction Schemes and Prescribed Requirements (Wales) Regulations 2013, [Schedule 7](https://www.legislation.gov.uk/wsi/2013/3029/schedule/7).
- Social Security (Credits) Regulations 1975, [regulation 8B](https://www.legislation.gov.uk/uksi/1975/556/regulation/8B).
- Employment and Support Allowance Regulations 2013, [regulation 62](https://www.legislation.gov.uk/uksi/2013/379/regulation/62) and [regulation 67](https://www.legislation.gov.uk/uksi/2013/379/regulation/67).
