# Contributory Employment and Support Allowance worked out from entered facts

By default `esa_contrib` pays `esa_contrib_reported`, the amount a survey or a
user reports. To have the model work out the award instead, set
`esa_contrib_use_assessed_award` to `true` and enter the facts below. The
calculated award then replaces the reported one, even when it is zero. No
dataset supplies these facts, so population results use reported amounts.

| Input | Meaning | Default |
| --- | --- | --- |
| `esa_contrib_use_assessed_award` | Work out the award. | `false` |
| `esa_contrib_assessed_conditions_met` | The person meets the National Insurance, capability, age and claim conditions. | `false` |
| `esa_contrib_assessed_support_group_weeks` | Whole weeks payable in the support group. | `0` |
| `esa_contrib_assessed_work_related_group_weeks` | Whole weeks payable after the assessment phase, outside the support group. | `0` |
| `esa_contrib_assessed_assessment_phase_weeks` | Whole weeks payable in the assessment phase. | `0` |
| `esa_contrib_assessed_weekly_pension` | Weekly pension payments that can reduce the award. | `0` |

Enter payable weeks for each year. A year without its own weeks pays nothing.
The model pays at most 52 weeks in a year. Count the 365 days across years
for the same pair of contribution years. Leave out days in the support group,
other days entitled to the support component and assessment days immediately
followed by either. For example, 13 assessment weeks followed immediately by
the support group leave all 52 later work-related weeks available. In 2025-26
that is £4,786.60 at £92.05 a week. Entering 39 weeks loses £1,196.65.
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
`esa_contrib_assessed_conditions_met` at `true` and enter the weeks. Housing
Benefit and Council Tax Reduction then give no disability premium for a hospital
stay, the person can't get Income Support, and the childcare schemes still count
the parent as unable to work. In these rules an award of any length counts
for the whole year.

For an otherwise qualifying young person, a positive calculated award
removes only its weeks from Child Benefit and the Pension Credit child
addition. Universal Credit uses the same fraction of the year for child
amounts because the weeks do not identify individual assessment periods.
For example, one week leaves 51 × £26.05 = £1,328.55 Child Benefit for an
only child in 2025-26. A younger sibling can move up during the exclusion.
If siblings both receive ESA, the model assumes their awards start together.
A positive reported award still excludes the whole year. A nil payment
alone excludes no weeks.

Universal Credit takes over the decision about the person's group:

- At least 26 weeks in the support group in the year give limited capability for
  work and work-related activity, and the higher health element.
- At least 26 weeks in the two groups together give limited capability for work.
  Until 2016-17 that brings the lower health element.

The model gives an element for a whole year or not at all, so it uses the answer
that holds for at least half of the 52 weeks. The work allowance follows the same
answer. With fewer weeks it falls back on `is_disabled_for_benefits`, but an
award with no support group weeks in the year always rules the higher element
out. To give another answer, set `uc_limited_capability_for_WRA` or
`uc_limited_capability_for_work`.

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
kept that component after 3 April 2017.

For unprotected claimants under 25, the model applies the main rate for
work-related weeks even from 3 April to 22 June 2017. For example, a
24-year-old claims on 10 April after eight weeks of extended sickness on
Jobseeker's Allowance. Five assessment weeks and five work-related weeks
ending 18 June should pay 10 × £57.90 = £579. The model pays £655, £76 too
much. Enter a reported amount for this interval (SI 2017/204 regulation 3
and SI 2017/581 regulations 1 and 8).

It doesn't take off a councillor's allowance either. Permanent health insurance
payments count as pension payments, unless the employee paid more than half of
the premium, so include them in `esa_contrib_assessed_weekly_pension`.

One support group week in a year in which some of the award is paid exempts the
family from the benefit cap for the whole year, as a reported award does. So for
about half a year in the support group, in a family that the cap would otherwise
reduce, net income can be further from the law than with the switch off.
For example, a single London council tenant aged 50 with £24,000 rent,
no children or earnings and one support week in 2025-26 gets £28,661.13
Universal Credit in the model. With one exempt assessment period including
the health element, the estimate is about £18,236 (UC regulations 73, 80A
and 83).

Some facts need their own input:

- When the 365 counted days run out, limited
  capability for work can go on. Set `uc_limited_capability_for_work` if the
  weeks left to enter are fewer than 26.
- Housing Benefit does not read the group for its main-phase personal allowance.
  Set `housing_benefit_has_main_phase_esa` for that. The £20 earnings disregard
  and the components for that phase are not modelled.
- An award reduced to nil does not bring the earnings disregards or the higher
  allowance for people under 25 that Council Tax Reduction gives with the
  allowance. For the permitted-work disregard, set
  `receives_limited_capability_for_work_credits`.

## Sources

- Universal Credit Regulations 2013, [regulation 66](https://www.legislation.gov.uk/uksi/2013/376/regulation/66) and [regulation 67](https://www.legislation.gov.uk/uksi/2013/376/regulation/67).
- Child Benefit (General) Regulations 2006, [regulation 8](https://www.legislation.gov.uk/uksi/2006/223/regulation/8), Universal Credit Regulations 2013, [regulation 5](https://www.legislation.gov.uk/uksi/2013/376/regulation/5) and State Pension Credit Regulations 2002, [regulation 4A](https://www.legislation.gov.uk/uksi/2002/1792/regulation/4A).
- Welfare Reform Act 2007, [section 1A](https://www.legislation.gov.uk/ukpga/2007/5/section/1A) and [section 2](https://www.legislation.gov.uk/ukpga/2007/5/section/2).
- Universal Credit Regulations 2013, [regulation 28](https://www.legislation.gov.uk/uksi/2013/376/regulation/28), [regulation 39](https://www.legislation.gov.uk/uksi/2013/376/regulation/39) and [regulation 40](https://www.legislation.gov.uk/uksi/2013/376/regulation/40).
- Social Security (Credits) Regulations 1975, [regulation 8B](https://www.legislation.gov.uk/uksi/1975/556/regulation/8B).
- Employment and Support Allowance Regulations 2013, [regulation 62](https://www.legislation.gov.uk/uksi/2013/379/regulation/62) and [regulation 67](https://www.legislation.gov.uk/uksi/2013/379/regulation/67).
