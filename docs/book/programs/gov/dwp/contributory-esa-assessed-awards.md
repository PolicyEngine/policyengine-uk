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

Enter the weeks for each year: a year without its own weeks pays nothing. An
award outside the support group lasts at most 365 days, counted across years, so
leave out weeks past that. The model pays at most 52 weeks in a year.

## An example

In 2025-26 a person of 50 is in the support group all year and has a pension of
£105 a week. The rate is £92.05 + £48.50 = £140.55. Half of the pension above
£85 comes off: £10.00. The award is £130.55 × 52 = £6,788.60. It is taxable, and
Universal Credit counts all of it.

## What the model leaves out

The calculation follows the Great Britain regulations. Northern Ireland has its
own, which have not been checked, so enter a reported award there.

The model doesn't test the contribution or capability conditions, and doesn't
work out part weeks, sanctions, or the rules for hospital and prison. From April
2017 it pays no work-related activity component, so it leaves out people who
kept that component after 3 April 2017.

## Sources

- Welfare Reform Act 2007, [section 1A](https://www.legislation.gov.uk/ukpga/2007/5/section/1A) and [section 2](https://www.legislation.gov.uk/ukpga/2007/5/section/2).
- Employment and Support Allowance Regulations 2013, [regulation 62](https://www.legislation.gov.uk/uksi/2013/379/regulation/62) and [regulation 67](https://www.legislation.gov.uk/uksi/2013/379/regulation/67).
