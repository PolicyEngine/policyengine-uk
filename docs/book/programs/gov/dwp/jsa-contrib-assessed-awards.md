# Assessed contribution-based Jobseeker's Allowance awards

PolicyEngine UK can calculate the financial award for an externally assessed
ordinary contribution-based Jobseeker's Allowance claim in Great Britain.
This component supports complete payable benefit weeks for one assessed
National Insurance contribution-year pair. It does not determine NI
qualification or reconstruct a claim from a person's current earnings.

## Choose the award source

By default, `jsa_contrib` uses `jsa_contrib_reported`, including a reported zero
and the existing treatment of earlier reports. Set
`jsa_contrib_use_assessed_award` to `true` to select
`jsa_contrib_calculated` instead. Assessed mode replaces the reported award
even when either source is zero; it never adds the two awards or chooses the
larger one. An explicit `jsa_contrib` input retains the model's usual input
override behaviour.

The selected `jsa_contrib` award enters downstream benefit and income
calculations, including taxable social security income, tax-credit income,
and the Universal Credit and Pension Credit tests for receipt of benefits
in a young person's own right.

## Supply complete assessed facts

All inputs below attach to the person for the model year.

| Input | Meaning | Default |
| --- | --- | --- |
| `jsa_contrib_use_assessed_award` | Select this financial calculation for a supported ordinary GB claim. | `false` |
| `jsa_contrib_assessed_conditions_met` | An external assessment confirms the NI contribution and non-financial claim conditions, including the applicable jurisdiction, age, work and education conditions. This is not the final financial entitlement. | `false` |
| `would_claim_jsa_contrib` | The person would claim the assessed award if entitled. This is a supplied receipt choice, not an imputed take-up probability. | `false` |
| `jsa_contrib_assessed_weekly_net_earnings` | Assessed weekly net earnings, in whole pennies, before the ordinary earnings disregard. | `0` |
| `jsa_contrib_assessed_weekly_pension` | Assessed weekly qualifying own pension, PPF and FAS payments, in whole pennies, after excluding death and survivor payments. | `0` |
| `jsa_contrib_assessed_payable_weeks` | Integer count of whole payable benefit weeks in the model year for this one assessed contribution-year pair, after waiting periods, linked spells, sanctions and entitlement used elsewhere. | `0` |

The weekly monetary facts are GBP amounts, such as `20.00`, rather than
annual totals or integer penny counts. Their annual definition period holds
a weekly assessment for that model year; it does not divide the amount by
52 or by the number of months. All included weeks must share the supplied
earnings, pension assessment and applicable age rate.
The model uses annual `age` to select one age-related JSA rate for all
assessed whole weeks, including when the person turns 25 during them.
These assessment facts affect only the JSA calculation. Supply annual
employment and pension income separately when they form part of the
household's full-year income.

Selecting assessed mode affirms that the supported assessment facts are
complete. Within that mode, an omitted or default monetary zero means an
assessed zero, not missing information. The conditions input records the
assessed NI and non-financial result, and the receipt input records whether
the person would claim. A zero payable-week count pays nothing.

Enter `jsa_contrib_assessed_payable_weeks` for each year with payable weeks.
The assessed switch and other facts carry forward. Omitted weeks count as
zero. For example, if 25 weeks are payable in one year and the last week
falls in the next, enter 25 and then 1. The model does not subtract earlier
weeks from a later entry. A new award on later contribution years also
needs its own entry.

In `Simulation`, an entry without a year counts for 2025 by default.
A multi-year entry such as `{"year:2026:2": 13}` supplies 13 weeks in
2026 and 13 in 2027. Projecting a single year's data leaves the weeks
in that year alone.

Leave assessed mode off when any required assessment fact is unknown or
incomplete. The model does not detect missing monetary facts, infer
qualification, or complete an assessment from those zeros.

For example, a person aged 60 in 2026 can supply:

```yaml
age: 60
jsa_contrib_use_assessed_award: true
jsa_contrib_assessed_conditions_met: true
would_claim_jsa_contrib: true
jsa_contrib_assessed_weekly_net_earnings: 20.00
jsa_contrib_assessed_weekly_pension: 70.00
jsa_contrib_assessed_payable_weeks: {2026: 26}
```

The existing 2026 age rate is £95.55 a week. The ordinary earnings deduction
is £15 and the qualifying pension deduction is £20, leaving £60.55 a week.
For 26 whole payable weeks, `jsa_contrib_calculated` and the selected
`jsa_contrib` are £1,574.30.

## Financial calculation

The calculation uses the existing dated under-25 or 25-and-over rate,
deducts assessed net earnings above the ordinary £5 disregard, and deducts
qualifying pension payments above £50. Negative inputs cannot increase the
age rate. A remaining weekly award below 10p is not payable; exactly 10p is
payable. The supplied whole payable weeks are floored at zero and limited
to 26 for this one contribution-year pair. The surviving weekly award is
multiplied by that week count.
The 182-day statutory limit is not treated as a fresh annual entitlement.

The calculation converts already assessed whole-penny amounts to integer
pence before arithmetic, avoiding floating-point errors at the 10p boundary.
Genuine fractions of a penny are outside this input contract: their
assessment and claimant-favourable rounding must be resolved before these
facts are supplied. The component does not assess or validate such
subpenny inputs. It also does not calculate net earnings from annual income,
which would require earnings timing and could create a dependency on tax
that itself includes the JSA award.

The new parameter series start alongside the existing contributory JSA
series in 2015. This does not establish verified historical claim coverage.

## Remaining scope

This component does not adjudicate NI contributions, select relevant tax
years, track waiting or linked periods, reconstruct sanctions or cumulative
entitlement, calculate part weeks, apply special-service earnings
disregards, assess survivor-pension exclusions, or impute population
eligibility and take-up. Assess those facts externally before using the
supported ordinary whole-week case. Broader New Style JSA implementation
remains tracked in [issue #2947](https://github.com/PolicyEngine/policyengine-uk/issues/2947).

The financial rules are in the Jobseeker's Allowance Regulations 2013:
[age rate and penny rounding (regulation 49)](https://www.legislation.gov.uk/uksi/2013/378/regulation/49),
[earnings deduction (regulation 50)](https://www.legislation.gov.uk/uksi/2013/378/regulation/50),
[pension deduction and exclusions (regulation 51)](https://www.legislation.gov.uk/uksi/2013/378/regulation/51),
[10p weekly minimum (regulation 52)](https://www.legislation.gov.uk/uksi/2013/378/regulation/52),
[net earnings (regulation 59)](https://www.legislation.gov.uk/uksi/2013/378/regulation/59)
and the [ordinary earnings disregard (Schedule paragraph 5)](https://www.legislation.gov.uk/uksi/2013/378/schedule).
The [Jobseekers Act 1995, section 5](https://www.legislation.gov.uk/ukpga/1995/18/section/5)
sets the duration limit for the same contribution years.
