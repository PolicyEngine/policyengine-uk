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

Supply `jsa_contrib_assessed_payable_weeks` for each year that has payable
weeks. The calculation pays nothing in a year without its own supplied count,
so weeks assessed for one year are not paid again in the next. The other
inputs, including `jsa_contrib_use_assessed_award`, keep their latest earlier
value in a later year that has none. Assessed mode therefore stays on, and
`jsa_contrib` is zero without a new count. To go back to reported awards in a
later year, set `jsa_contrib_use_assessed_award` to `false` for that year, and
enter that year's own `jsa_contrib_reported`, zero included. Without one, the
model uses the latest earlier report, uprated.

An earlier value carries forward only if nobody has a value for the later year.
When a situation gives one of these inputs to one person for a year, another
person without an entry for that year can get the input's default instead of
their own earlier value: `false`, or £0. For example, if one person's switch is
set to `false` for 2026, the switch of another person with no 2026 entry can go
off too. So when an input changes for anyone in a year, enter it for everyone
who uses an assessed award.

`UKSingleYearDataset.from_simulation(simulation, year)` writes each input's value
in the export year, carried forward or not. If the simulation holds an earlier
year's count, the exported dataset holds it as its own year's, and a simulation
built from that dataset pays the weeks again. Before you use the dataset, set
`jsa_contrib_assessed_payable_weeks` to that year's own weeks, or to zero if it
has none. `to_input_dataframe()` keeps each input in the year it was supplied for.

`UKMultiYearDataset.reset_uprating()` gives later years the first year's records.
If a later year holds the same people, benefit units and households, with each
person in the same ones, it keeps its own weeks and its own other assessment
inputs, and one that it doesn't store takes the latest earlier value. From the
first year that someone's assessed mode is on, they also keep their own
`jsa_contrib_reported` for each year that stores one, for when they go back to
reported awards. Otherwise the year's assessment inputs are dropped with the
rest of its records, and a count above zero is refused. A new household or
benefit unit ID is enough to cause this, even if the person is the same.

A report that a reset or a projection wrote is projected again at the next
reset, so a change to an earlier year's report or to the growth rates reaches
the later years after one reset. Only a report that differs from the projected
one counts as entered.

A saved file doesn't say which reports were projected. After you load one, a
reset therefore keeps every stored report from the first year that someone's
assessed mode is on, and gives a warning. If you then change an earlier year's
report or the growth rates, one reset is already enough to leave the old
projection in place. Uprating a loaded dataset without a reset does the
opposite: it projects every report again, entered ones included. So before you
reset a loaded dataset, delete the `jsa_contrib_reported` column from each later
year that should be projected again, and enter people's own later reports after
the last uprating.

A policyengine-core dataset file with several years also keeps each year's
weeks, other assessment inputs and such reports, matched by person ID. The
loader projects everything else, `age` included, from the first year. Someone
who is 24 in the first year and 25 in the second is therefore paid the rate for
under 25 in both. A `UKMultiYearDataset` keeps each year's own ages, unless it is
reset.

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
jsa_contrib_assessed_payable_weeks: 26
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
