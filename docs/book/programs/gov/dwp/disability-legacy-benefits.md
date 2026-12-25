# DLA and Severe Disablement Allowance

PolicyEngine UK models two **legacy** DWP disability benefits alongside
the current PIP (see [PIP point system](./pip-points-plan.md)):

- **Disability Living Allowance (DLA)** — closed to new working-age
  claims in April 2013 but still paid to existing recipients and to
  children under 16 outside Scotland.
- **Severe Disablement Allowance (SDA)** — closed to new claims in
  April 2001 and replaced by Incapacity Benefit / ESA / Universal Credit;
  legacy recipients continue to receive it.

Both are non-means-tested and count in the `household_benefits`
aggregate, which sums the variables marked `budget: benefit` in
`policyengine_uk/programs.yaml`, including `dla` and `sda`.

## Disability Living Allowance

DLA has two independent components, each with its own band structure:

| Component | Bands | Variable | Parameter file |
|-----------|-------|----------|----------------|
| Mobility (`dla_m`) | Higher / Lower / None | `dla_m` | `gov/dwp/dla/mobility/{higher,lower}.yaml` |
| Self-care (`dla_sc`) | Higher / Middle / Lower / None | `dla_sc` | `gov/dwp/dla/self_care/{higher,middle,lower}.yaml` |

A claimant's band on each component is taken from the dataset inputs
`dla_m_category` and `dla_sc_category` (each an enum on `Person`). For
each band the formula multiplies the published **weekly** rate by
`WEEKS_IN_YEAR` to produce an annual amount. The mobility component is
zero below age 3 (higher rate) or 5 (lower rate). Both components are zero
for a person in Scotland on Child Disability Payment (`uses_cdp`). The
combined award is

```python
dla = dla_sc + dla_m
```

i.e. a recipient on the higher mobility rate and the higher self-care
rate stacks both, producing the maximum DLA award.

### Eligibility (informational)

Apart from the mobility age limits, PolicyEngine doesn't re-derive
eligibility for DLA because the dataset
records categorical band assignments rather than the underlying
self-care / mobility activity scores. New claims have been routed to
PIP for working-age claimants since April 2013, so the population that
remains on DLA is overwhelmingly:

- children under 16 outside Scotland (DLA continues to be available),
- adults who were on DLA on 8 April 2013 and have not yet been migrated
  to PIP at reassessment.

Migration to PIP is handled by the calibration step in
`policyengine-uk-data`, not by a re-derivation here.

## Severe Disablement Allowance

SDA is a single weekly flat-rate payment, exposed as the variable `sda`.
Eligibility is treated as binary and read straight from the dataset
input `sda_reported`:

```python
sda_pre_overlap = (sda_reported > 0) * gov.dwp.sda.maximum * WEEKS_IN_YEAR
sda = max(sda_pre_overlap - overlapping benefits, 0)
```

The overlapping benefits (`gov.dwp.sda.overlapping_benefits`) are the State
Pension without its additional pension or age addition, contributory ESA and
JSA, Incapacity Benefit, Maternity Allowance, Widowed Parent's Allowance
without its additional pension, and war widow's or widower's pension. The
[Overlapping Benefits Regulations 1979](https://www.legislation.gov.uk/uksi/1979/597/contents)
regulations 4, 6 and 12 deduct them. Rules that turn on entitlement rather than
payment, such as those for a partner in Tax-Free Childcare, read
`sda_pre_overlap`.

The Regulations compare benefits for the same weeks, and the model holds annual
amounts. Enter `sda_overlapping_benefit_weeks` for someone who had the other
benefits for part of the year. The deduction is then at most the allowance for
those weeks. Without it, the model takes them as paid all year, which can deduct
too much. Three limits keep the result at least as near to the weekly rules as
paying the allowance in full, for a benefit paid at one rate:

- Maternity Allowance takes off at most 39 weeks of the allowance.
- A benefit takes off no more than twice the allowance for each week that its
  amount must cover at its highest rate.
- State Pension that someone reached in the year is taken as the full new rate,
  paid for part of the year.

For example, £4,826 of new State Pension in 2026-27 is 20 weeks at the full
£241.30, and the Regulations leave £3,819.20 of the allowance. The model gives
that with the 20 weeks entered, and also without them to someone who reached
State Pension age in the year. To someone who reached it earlier it gives
£1,432.20 without them. The limits also leave part of the allowance to some
people paid a small new State Pension, war widow's pension or Incapacity Benefit
all year: enter 52 weeks for them.

The limits don't hold in two cases. One is additional pension that isn't
entered. The other is a new State Pension above the full rate, paid for part of
a year after the one in which it was reached. Enter the weeks or the split there.

Some parts of a payment don't overlap, and reports don't show them. Enter the
additional pension in Widowed Parent's Allowance as
`widowed_parents_allowance_additional_pension`; without it the whole payment
counts. `war_widows_pension` can also include a rent allowance, a payment for
need or a payment under another armed forces scheme, which regulation 2 leaves
out, and the model deducts those too.

Losing the allowance can leave a household better off. Pension Credit can rise
by as much, and even a small guarantee credit brings full Housing Benefit,
Council Tax Reduction and a higher Winter Fuel Payment. Pension Credit's higher
earnings disregard and the £20 disregard in pension-age Housing Benefit need the
allowance to be paid, so they end when nothing is left of it.

The model assumes recipients are entitled to the **maximum** age-related
addition. This is a deliberate simplification: SDA was closed to new
claims in 2001 and the remaining caseload is small and old enough that
nearly all recipients qualify for the highest age-related addition.

## Universal Credit income treatment

Universal Credit counts a claimant's or assessed partner's Incapacity Benefit
(`incapacity_benefit`) and modeled SDA award (`sda`) as unearned income, reducing
the award pound for pound up to the maximum UC award. A positive `sda_reported`
input therefore counts the modeled maximum SDA amount less any overlapping
benefits, not the reported cash amount. Other benefit units' income and same-unit nonclaimants' income remain
outside the existing assessed-claimant aggregation.

[GB transitional regulation 25(1)](https://www.legislation.gov.uk/uksi/2014/1230/regulation/25)
adds both benefits from 16 June 2014. The model preserves the original 2013
income list and adds them at that date, including in the later list containing
Carer Support Payment. Annual calculations from 2015 read the 30 April value.
The first, part-year 2014 annual treatment remains unresolved
([#1807](https://github.com/PolicyEngine/policyengine-uk/issues/1807)); the dated
entry does not provide assessment-period calculations or proration. The
[NI transitional counterpart](https://www.legislation.gov.uk/nisr/2016/226/regulation/26)
supports current commenced NI claims, not an assertion of NI commencement in
2014.

Carer's Allowance enters UC income after the existing overlapping-benefit
adjustment. Within the allowance's positive residual, an extra pound of annual
IB replaces a pound of Carer's Allowance, leaving their combined UC income
unchanged. Once the allowance is zero, further IB increases UC income. This
annual netting does not represent benefit spells at different weekly rates.

The focused household tests retain live UC eligibility, disability/carer
elements and final awards. Legacy receipt and disability-assessment inputs are
assumptions, not a re-derivation of IB/SDA entitlement. The care-hours interface
does not identify the person cared for, and reads their qualifying benefit only
from the input `cares_for_severely_disabled_person`, which defaults to true. No
private-data impact or Axiom parity has been measured.

## References

- DLA primary statute: [Social Security Contributions and Benefits Act 1992 s. 71](https://www.legislation.gov.uk/ukpga/1992/4/section/71).
- DLA closure to new working-age claims: [Welfare Reform Act 2012 Part 4](https://www.legislation.gov.uk/ukpga/2012/5/part/4) and [The Personal Independence Payment (Transitional Provisions) Regulations 2013 (SI 2013/387)](https://www.legislation.gov.uk/uksi/2013/387/contents).
- DWP, [Disability Living Allowance: detailed information](https://www.gov.uk/disability-living-allowance).
- SDA primary statute: [Social Security Contributions and Benefits Act 1992 s. 68](https://www.legislation.gov.uk/ukpga/1992/4/section/68) (since repealed for new claims).
- SDA closure to new claims: [The Welfare Reform and Pensions Act 1999 s. 65](https://www.legislation.gov.uk/ukpga/1999/30/section/65).
- DWP, [DLA and SDA caseload statistics](https://www.gov.uk/government/collections/disability-living-allowance-statistics) used by `policyengine-uk-data` for calibration.
