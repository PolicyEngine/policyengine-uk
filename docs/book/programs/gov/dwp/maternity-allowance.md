# Maternity Allowance

DWP pays Maternity Allowance to women who can't get Statutory Maternity Pay but
have worked recently: employees who changed jobs or stopped work, self-employed
women, and women who worked unpaid in the business of a self-employed spouse or
civil partner.

## Reported by default

`maternity_allowance` pays `maternity_allowance_reported`, the amount a survey
or a user reports. To have the model work out the award instead, set
`maternity_allowance_use_assessed_award` to `true` and enter the facts below.
The calculated award then replaces the reported amount, even when it is zero.
The model never adds the two. No dataset supplies these facts, so population
results use reported amounts.

## The facts to enter

| Input | Meaning | Default |
| --- | --- | --- |
| `maternity_allowance_use_assessed_award` | Work out the award instead of using the reported amount. | `false` |
| `maternity_allowance_assessed_basis` | Which of the four rules below applies. | `AVERAGE_EARNINGS` |
| `maternity_allowance_assessed_weeks_in_work` | Weeks worked, for any part of the week, in the 66 weeks before the week the baby is due. | `0` |
| `maternity_allowance_assessed_average_weekly_earnings` | Earnings in the 13 best-paid of those weeks, divided by 13. Read only for `AVERAGE_EARNINGS`. | `0` |
| `maternity_allowance_assessed_payable_weeks` | Weeks of the award that fall in the model year. | `0` |

Enter the payable weeks for each year. An award that runs past 5 April needs its
weeks split between the two years, and a year with no number of its own pays
nothing. The other facts keep their latest earlier value.

## The weekly rate

Every rule needs at least 26 weeks in work.

| Basis | Weekly rate | Weeks, at most |
| --- | --- | --- |
| `AVERAGE_EARNINGS` | 90% of average weekly earnings, up to the standard rate. Nothing if they average under £30. | 39 |
| `SELF_EMPLOYED_CLASS_2` | The standard rate: she has Class 2 National Insurance contributions for at least 13 of the 66 weeks. | 39 |
| `SELF_EMPLOYED_NO_CLASS_2` | £27, which is 90% of £30: she could have paid Class 2 contributions but paid none. | 39 |
| `PARTNERS_BUSINESS` | £27, and her spouse or civil partner has Class 2 contributions for the 26 weeks. | 14 |

The standard rate is £194.32 a week in 2026-27. The parameters under
`gov.dwp.maternity_allowance` hold it for each year from 2015-16.

Since April 2024, a self-employed person whose profits reach the small profits
threshold is treated as having paid Class 2 contributions.

A self-employed woman with 1 to 12 weeks of Class 2 contributions uses
`AVERAGE_EARNINGS`. Count each of those weeks as the standard rate in force that
week divided by 0.9, and each other week as £30. With six such weeks at the
2026-27 rate, the average is (6 × £215.91 + 7 × £30) ÷ 13 = £115.80, and the
allowance is about £104.22 a week. A woman who also had a job adds her pay in
each week before choosing the best 13.

## An example

A woman averaged £310 a week in a job she left while pregnant. She worked in 60
of the 66 weeks, and all 39 weeks of her award fall in 2026-27.

```yaml
maternity_allowance_use_assessed_award: true
maternity_allowance_assessed_basis: AVERAGE_EARNINGS
maternity_allowance_assessed_weeks_in_work: 60
maternity_allowance_assessed_average_weekly_earnings: 310
maternity_allowance_assessed_payable_weeks: 39
```

90% of £310 is £279, so she gets the standard rate: 39 × £194.32 = £7,578.48.
The allowance isn't taxable. Universal Credit counts all of it as income.

## What the model doesn't work out

The model doesn't test the pregnancy, the claim, or whether she can get
Statutory Maternity Pay. It doesn't take off weeks lost to working during the
award (more than 10 days, or any day for `PARTNERS_BUSINESS`), or to an
overlapping benefit such as Widowed Parent's Allowance. Leave such weeks out of
the payable weeks. The model doesn't work out average earnings from
`employment_income`, because they come from the 66 weeks before the baby is due
and not from the model year. It doesn't round the weekly rate to the penny.

## Sources

- Social Security Contributions and Benefits Act 1992,
  [section 35](https://www.legislation.gov.uk/ukpga/1992/4/section/35),
  [section 35A](https://www.legislation.gov.uk/ukpga/1992/4/section/35A) and
  [section 35B](https://www.legislation.gov.uk/ukpga/1992/4/section/35B); and
  [section 11(5A) to (5C)](https://www.legislation.gov.uk/ukpga/1992/4/section/11)
  on Class 2 contributions treated as paid.
- [Social Security (Maternity Allowance) (Earnings) Regulations 2000](https://www.legislation.gov.uk/uksi/2000/688).
- [Social Security (Maternity Allowance) Regulations 1987, regulation 2](https://www.legislation.gov.uk/uksi/1987/416/regulation/2),
  on work during the award.
- Statutory Maternity Pay (General) Regulations 1986,
  [regulation 2](https://www.legislation.gov.uk/uksi/1986/1960/regulation/2) (39
  weeks) and [regulation 6](https://www.legislation.gov.uk/uksi/1986/1960/regulation/6)
  (the standard rate).
- GOV.UK, [Maternity Allowance](https://www.gov.uk/maternity-allowance/what-youll-get).
