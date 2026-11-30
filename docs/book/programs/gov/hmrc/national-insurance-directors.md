# Company-director National Insurance

## Supported Class 1 schedules

The person-level input `is_full_year_category_a_director` declares that
a person was a director throughout the tax year, had one employment and
was in category A throughout. It defaults to `False`. The model uses the
declaration for annual employee Class 1 contributions in 2022–23 and
2023–24 and annual employer Class 1 contributions in 2022–23.
Supply the declaration for each tax year it covers.

[Regulation 8(3) of the Social Security (Contributions) Regulations
2001][reg8] sets the earnings period to the year for a director of the
company at the beginning of that year.

HMRC publishes the annual category A director schedules for
[2022–23][rates] and [2023–24][rates2023].

| Tax year | Primary threshold | Main employee rate | Upper earnings limit | Additional employee rate |
| --- | ---: | ---: | ---: | ---: |
| 2022–23 | £11,908 | 12.73% | £50,270 | 2.73% |
| 2023–24 | £12,570 | 11.5% | £50,270 | 2% |

For example, £30,000 of annual NI earnings produces £2,303.1116 before
monetary rounding: (£30,000 − £11,908) × 12.73%. The model retains its existing
floating-point representation; this is not a new payroll rounding rule.
The director route uses the existing `ni_class_1_income` earnings definition,
including its statutory-pay components, and the existing final `ni_liable`
age gate. The Class 4 annual maximum uses primary Class 1 contributions,
so the annual schedule can also change Class 4 for a director with trading
profits.

The [Health and Social Care Levy (Repeal) Act 2022][repeal] sets the
secondary Class 1 rate at 14.53% for a director's annual earnings period.
At £30,000 of annual NI earnings and a £9,100 secondary threshold, the
employer pays £3,036.77.

A policy-test input for this restricted case is:

```yaml
period: 2022
input:
  age: 40
  employment_income: 30000
  is_full_year_category_a_director: true
output:
  ni_class_1_employee: 2303.1116
  ni_class_1_employer: 3036.77
```

The primary and additional component variables allocate their respective
annual liabilities equally over twelve model months. Adding the months
recovers the annual liability. These allocations are **not** statutory
interim payroll deductions, observed monthly cash, cumulative year-to-date
charges or a model of bonus timing. The annual earnings interface does not
represent when pay was received.

## Why this differs from the ordinary route

The ordinary employee route reads weekly thresholds and converts them to
monthly equivalents. Existing fiscal parameter processing samples 30 April:
model year `2022` therefore uses the ordinary employee rate and threshold
in force on 30 April 2022. That convention does not reproduce the distinct
annual director schedule above. Annual salary inputs alone do not make the
two routes equivalent for 2022–23.

The director parameters store annual thresholds in pounds. Each coverage
parameter selects its schedule for model year `2022` or `2023`, respectively.
The [National Insurance Contributions (Reduction in Rates) Act 2023][reduction]
sets the 11.5% main rate for the annual director earnings period in 2023–24.
Broader fiscal-year representation is tracked in
[#1807](https://github.com/PolicyEngine/policyengine-uk/issues/1807).

## Remaining limits

HMRC describes a [standard annual method and an alternative method][directors].
The alternative method uses pay-period calculations during the year and
reconciles to the annual amount at year end. This page and the model's new
route concern the supported full-year annual liability, not either method's
in-year payment sequence.

Appointment years, category changes, multiple employments and other years
remain outside this implementation. A contribution amount supplied as an
input takes precedence over the calculated liability.

This is a partial response to
[#721](https://github.com/PolicyEngine/policyengine-uk/issues/721), which
remains open. It introduces no director imputation, population estimate or
encoded policy-parity claim.

## References

- [Social Security (Contributions) Regulations 2001, regulation 8][reg8] — earnings periods for directors.
- [Social Security Contributions and Benefits Act 1992, section 8](https://www.legislation.gov.uk/ukpga/1992/4/section/8) — calculation of primary Class 1 contributions.
- [HMRC NIM12000 — Class 1 NICs: company directors](https://www.gov.uk/hmrc-internal-manuals/national-insurance-manual/nim12000).
- [HMRC CA44 — National Insurance for company directors](https://www.gov.uk/government/publications/ca44-national-insurance-for-company-directors).

[rates]: https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023
[rates2023]: https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2023-to-2024
[reduction]: https://www.legislation.gov.uk/ukpga/2023/57/schedule/paragraph/1/enacted
[repeal]: https://www.legislation.gov.uk/ukpga/2022/43/schedule/paragraph/5/enacted
[directors]: https://www.gov.uk/employee-directors
[reg8]: https://www.legislation.gov.uk/uksi/2001/1004/regulation/8
