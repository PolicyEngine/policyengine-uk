# Company-director National Insurance

## Which years have special director rates

A director in post at the start of the tax year has an annual earnings period.
From 2015–16 to 2026–27, only two tax years had midyear Class 1 changes
that called for special annual rates for directors:

| Tax year | Employee NI for directors | Employer NI for directors |
| --- | --- | --- |
| 2022–23 | 12.73% and 2.73%, threshold £11,908 | 14.53% |
| 2023–24 | 11.5% and 2%, threshold £12,570 | 13.8%, as for other employees |
| Other years | As for other employees | As for other employees |

The explicit Person/year input `is_full_year_category_a_director` selects these
rates for a person who was a director throughout the tax year, had one
employment and was in category A until State Pension age. The input defaults
to `False` and
the model does not infer it from salary, dividends or company ownership.
In 2015–16, `True` selects the annual rebate limits for a contracted-out
director. When the rebate absorbs the calculated contribution, the Class 4
maximum uses the £8,060 annual primary threshold on pay from liable paydays.
This calculation assumes one job. It does not apply if you enter primary
NI for any month or supply qualifying earnings separately.
In the other years `True` leaves the ordinary calculation unchanged.
A value entered for one year carries forward to later years, like
other inputs, so enter `False` for a later year in which it is not so.

Regulation 8(3) also gives the whole-year earnings period to a person who was a
director when the tax year began and left the post during it. The input does
not say when a person left. For a person whose only pay in the year came from
that company, in category A, `True` gives the right rates all the same. A
person appointed during the year has a shorter earnings period (regulation
8(2)), which the model does not work out: leave the input `False`.

Annual assessment can also matter when rates stay the same. Outside the two
special-rate years the model uses ordinary monthly calculations even if a
director turns 16 or reaches State Pension age during the year. For example,
a director paid £30,000 evenly who turns 66 on 6 October 2024 has six liable
paydays. The model charges £697.20 in 2024–25. Applying the full annual
threshold gives 8% × (£15,000 − £12,570) = £194.40, a difference of £502.80.

In the other years the model multiplies the weekly thresholds by 52, for
directors as for every employee. In years up to 2020–21 the annual thresholds in
[regulation 11 of the 2001 Regulations][reg11] differ from that by up to £34,
which changes employee NI by less than £4 a year.

## The 2022–23 employee schedule

[Regulation 8(3) of the Social Security (Contributions) Regulations
2001][reg8] sets the earnings period to the year for a director of the
company at the beginning of that year.

HMRC's [2022–23 employer guidance][rates] gives this annual director schedule:

| Annual NI earnings | Employee rate |
| --- | ---: |
| Up to £11,908 | 0% |
| Above £11,908 up to £50,270 | 12.73% |
| Above £50,270 | 2.73% |

For example, £30,000 of annual NI earnings produces £2,303.1116 before
monetary rounding: (£30,000 − £11,908) × 12.73%. The model retains its existing
floating-point representation; this is not a new payroll rounding rule.
The [Health and Social Care Levy (Repeal) Act 2022][repeal], Schedule
paragraph 5, sets the two rates.
The director route uses the existing `ni_class_1_income` earnings definition,
including its statutory-pay components, and the monthly `ni_class_1_primary_liable`
age gate. Income-tax and other NI formulas and rates remain unchanged.
Their outputs need not all be unchanged: the existing Class 4 annual
maximum uses primary Class 1 contributions, so it can change for a director
who also has trading profits. That is propagation through the existing cap,
not a new Class 4 rule or a certification of all mixed-income cases.

No primary Class 1 contribution is due on pay before 16 or after State Pension age
(SSCBA 1992 s. 6(1) and (3)). Employer liability continues after pension age.
In the two special-rate years the model assumes equal month-end payments and
leaves out the paydays outside those ages, as for other employees, but keeps the
annual thresholds whole. A director paid £30,000 who reaches State Pension age on
6 October 2022 has £15,000 before then: 12.73% × (£15,000 − £11,908) = £393.61.

A policy-test input for this restricted case is:

```yaml
period: 2022
input:
  age: 40
  employment_income: 30000
  is_full_year_category_a_director: true
output:
  ni_class_1_employee: 2303.1116
```

The primary and additional component variables allocate their respective
annual liabilities equally over liable paydays in both special-rate years.
Each component is zero in every other month. Adding the months
recovers the annual liability. These allocations are **not** statutory
interim payroll deductions, observed monthly cash, cumulative year-to-date
charges or a model of bonus timing. The annual earnings interface does not
represent when pay was received.

## The 2023–24 employee schedule

The main rate fell from 12% to 10% on 6 January 2024. The [National Insurance
Contributions (Reduction in Rates) Act 2023][reduction], Schedule paragraph 1,
gives directors 11.5% for the whole year. HMRC's [2023–24 employer
guidance][rates2023] gives the same table:

| Annual NI earnings | Employee rate |
| --- | ---: |
| Up to £12,570 | 0% |
| Above £12,570 up to £50,270 | 11.5% |
| Above £50,270 | 2% |

£30,000 of annual NI earnings produces (£30,000 − £12,570) × 11.5% = £2,004.45.

For a director liable all year, the saving against the model’s ordinary
12% main rate is at most 0.5% × (£50,270 − £12,570) = £188.50. A director
who turns 66 on 6 October 2023 has six liable paydays. At £30,000 annual
pay, employee NI falls from £1,045.80 to £279.45. At £120,000 it rises from
£2,959.30 to £4,530.10 because £60,000 of liable earnings fills the whole
main-rate band and leaves £9,730 charged at 2%.

## What else reads the employee rates

Income-related ESA takes the employee contributions off pay before it compares
the pay with the earnings limits
([regulation 96(3) of the Employment and Support Allowance Regulations
2008][esa96]). For a person with this input set to `True`, it takes them off at
the director rates above, in both years. Universal Credit takes off the
employee contributions the model works out, so it follows the director rates
too. So do Housing Benefit, Income Support, Pension Credit, council tax
reduction and Carer's Allowance. A director's smaller contributions leave more
pay to count, which can lower these awards. Income-related ESA and Carer's
Allowance stop altogether once earnings pass a limit. Carer Support Payment
reads the same earnings, but the model pays it only from 2025–26, when no
director rates apply.

The Universal Credit minimum income floor is worked out on assumed earnings, not
on the director's own pay, and this input does not change it. By default it takes
off what a self-employed person would pay on those earnings, Class 2 and Class 4.
With the parameter
`gov.dwp.universal_credit.means_test.minimum_income_floor.self_employed_national_insurance`
set to `false`, it takes off Class 1 at the ordinary employee rates, for a
director too.

## Employer NI in 2022–23

The employer rate fell from 15.05% to 13.8% on 6 November 2022. The 2022 Act,
Schedule paragraph 5, sets 14.53% for directors for the whole year, above the
£9,100 threshold. On £30,000 of pay the employer owes
(£30,000 − £9,100) × 14.53% = £3,036.77. The measures of employer cost and of
NI on salary sacrifice above the cap use the same rate.

An election for a veteran or special tax site uses the same annual rate above
the applicable whole-year limit.

For employer NI in 2022–23, also set `is_full_year_category_a_director`
for a full-year director moving into A from M at 21 or from H at 25 as an
apprentice. Leave it out for someone in M or H throughout the year.
An apprentice turning 21 stays in H.

Following [CA44 of November 2022][ca44], paragraphs 57 to 59, earlier pay
uses the annual bands first. The model counts equal month-end payments
strictly before the birthday. Only earlier pay over £50,270 is charged.
Later pay, including a payment on the birthday, uses whatever remains of the
£9,100 threshold. At £30,000 with a 6 October birthday, six earlier payments
total £15,000. The other £15,000 bears 14.53%, giving £2,179.50.

Where a reform changes employer NI, the model by default changes pay so that the
employer's cost [stays the same][incidence], as far as it can. Pay can't fall
below zero, and the parameter for employee incidence can pass on only a part. For
example, a director in 2022–23 has £100 of pay and £12,000 of employer pension
contributions. If a reform charges those, pay falls to zero, and the cost still
rises from £12,100 to £12,421.37: (£12,000 − £9,100) × 14.53% = £421.37. The change
of pay applies to a person only if the
reform changes the rate, the threshold or the pension exemption of the employer
charge on that person. A reform of the ordinary rate in 2022–23 leaves a
director's pay alone, and a reform of the director rate leaves other employees'
pay alone, whoever else is in the simulation.

## Why this differs from the ordinary route

For ordinary employees, the model takes the main rate and weekly thresholds
in force on 30 April and converts the thresholds to monthly amounts. For pay
above the upper earnings limit, it uses the additional rate in force on
each month-end payday. Model year `2022` covers April 2022 to March 2023.
The additional rate is 3.25% for the seven paydays from April to October
and 2% for the five from November to March. Full-year Category A directors
use the annual schedules above.

The model uses April's 12% main employee rate throughout 2023–24. In
2022–23 it uses April's 15.05% employer rate for an ordinary employee in
one band all year. When age splits the employer charge across paydays,
it weights those paydays by the rates in force. An employee with even pay
through the year really pays about the same as a director, because the change
in rate covers part of their year too. So most of the gap between the two
routes comes from the April rate, not from a tax advantage for directors.

The director parameters store annual thresholds, with raw dates starting
6 April 2022 and 6 April 2023. Each year has its own implementation-coverage
parameter, true only for that tax year, mapping to model years `2022` and
`2023` under that same fiscal convention. Director law continues after
2023–24, at the same rates as for other employees. If a rate changes during a
later year, that year needs its own schedule here. For a person with this input
set to `True`, a reform of the ordinary employee rates or thresholds in 2022–23
or 2023–24 does not change their own Class 1 contributions, and a reform of the
ordinary employer rate in 2022–23 does not change their employer's. Change the
director parameters as well. The employer threshold is shared, so a reform of it
reaches both. Other calculations that read the ordinary rates, such as the
minimum income floor option above, still follow a reform of them. Broader
fiscal-year representation remains
separate work under
[#1807](https://github.com/PolicyEngine/policyengine-uk/issues/1807).

## Remaining limits

HMRC describes a [standard annual method and an alternative method][directors].
The alternative method uses pay-period calculations during the year and
reconciles to the annual amount at year end. This page and the model's new
route concern the supported full-year annual liability, not either method's
in-year payment sequence.

The year of appointment remains outside this implementation. For a director
appointed during the year, [regulation 8(2)][reg8] sets an earnings period from
the week of appointment to the end of the tax year, and regulation 11 reduces
the thresholds in proportion to the weeks. That lowers the thresholds in every
year, not only the two above. The model would need the number of weeks and the
pay before and after the appointment. Do not set the input for that year.

Other category changes and multiple employments remain outside it. The annual
rule for a director's 21st or 25th birthday holds in other years, too, but the
model applies it in 2022–23 only: at £30,000 with a birthday on 6 October 2023
the employer owes £2,070.00, and the model gives £1,442.10. An
explicit contribution output supplied by a user retains the existing input
override contract; the new fact does not validate that supplied amount.

This is a partial response to
[#721](https://github.com/PolicyEngine/policyengine-uk/issues/721), which
remains open. It introduces no director imputation, population estimate or
encoded policy-parity claim.

## References

- [Social Security (Contributions) Regulations 2001, regulation 8][reg8] — earnings periods for directors.
- [Social Security Contributions and Benefits Act 1992, section 8](https://www.legislation.gov.uk/ukpga/1992/4/section/8) — calculation of primary Class 1 contributions.
- [Health and Social Care Levy (Repeal) Act 2022, Schedule paragraph 5][repeal] — rates for directors in 2022–23.
- [National Insurance Contributions (Reduction in Rates) Act 2023, Schedule paragraph 1][reduction] — rates for directors in 2023–24.
- [HMRC NIM12000 — Class 1 NICs: company directors](https://www.gov.uk/hmrc-internal-manuals/national-insurance-manual/nim12000).
- [HMRC CA44 — National Insurance for company directors](https://www.gov.uk/government/publications/ca44-national-insurance-for-company-directors).

[rates]: https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023
[directors]: https://www.gov.uk/employee-directors
[ca44]: https://assets.publishing.service.gov.uk/media/635117b4d3bf7f6183b857dc/CA44_Nov_2022.pdf
[incidence]: ../../../assumptions/employer-ni-incidence.md
[reg8]: https://www.legislation.gov.uk/uksi/2001/1004/regulation/8
[reg11]: https://www.legislation.gov.uk/uksi/2001/1004/regulation/11/2020-04-06
[repeal]: https://www.legislation.gov.uk/ukpga/2022/43/schedule/paragraph/5
[reduction]: https://www.legislation.gov.uk/ukpga/2023/57/schedule/paragraph/1
[esa96]: https://www.legislation.gov.uk/uksi/2008/794/regulation/96
[rates2023]: https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2023-to-2024
