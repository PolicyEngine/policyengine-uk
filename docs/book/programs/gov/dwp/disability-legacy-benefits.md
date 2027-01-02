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

The [Overlapping Benefits Regulations 1979](https://www.legislation.gov.uk/uksi/1979/597/contents)
(regulations 4, 6 and 12) take these off (`gov.dwp.sda.overlapping_benefits`):
State Pension without its additional pension or age addition, Incapacity
Benefit, Maternity Allowance, contributory JSA and ESA, Widowed Parent's
Allowance, and a war widow's or widower's pension. In Northern Ireland the
model leaves the war widow's pension out, as it does for Carer's Allowance,
until Northern Ireland's own regulations can be read.

The additional pension in Widowed Parent's Allowance doesn't overlap either,
but the model has no separate amount for it and takes the whole benefit off.

The rules work week by week. The model compares annual amounts. For the other
benefits that gives the same result where each is paid at one rate all year. A State
Pension that starts during the year takes nothing off the time before State
Pension age. Enter `sda_overlapping_benefit_weeks` where the other benefits
were paid for part of the year, and `war_widows_pension_weeks` for a war
widow's pension. In 2026-27, 24 weeks of Incapacity Benefit at £247.25 leave
28 × £119.35 = £3,341.80 with the weeks entered, and £272.20 without them.

Rules that ask about entitlement read `sda_pre_overlap`: childcare support and
the Income Support disability premium. So do Carer's Allowance and Carer
Support Payment, which the allowance alone reduces to nil. Rules that ask
whether the allowance is received or payable read `sda`, among them the higher
earnings disregard in Pension Credit and the £20 disregard in pension-age
Housing Benefit.

The model assumes recipients are entitled to the **maximum** age-related
addition. This is a deliberate simplification: SDA was closed to new
claims in 2001 and the remaining caseload is small and old enough that
nearly all recipients qualify for the highest age-related addition.

## Income Support income treatment

These rules cover Great Britain claimants below Pension Credit qualifying
age, including those with an older partner. From 2015 the model uses the
full ESA couple pensioner premium rate for mixed-age couples when it exceeds
the ordinary disability premium. Under [Schedule 2 paragraphs 5 and 6](https://www.legislation.gov.uk/uksi/1987/1967/schedule/2)
the pensioner premium replaces both ordinary and enhanced disability
premiums. Severe disability and carer premiums can still apply.

In Northern Ireland the model counts SDA, IIDB and Maternity Allowance in
full if no adult has reached Pension Credit qualifying age by 6 October.
[Schedule 9 to SR 1987/459](https://www.legislation.gov.uk/nisr/1987/459/schedule/9)
exempts none of them. With SDA or IIDB, the disability premium and earnings
rules below apply there too. Two kinds of family keep their award without
SDA and IIDB being counted:

- A couple whose partner reaches that age later in the year. The model can't
  add the pensioner premium for the remaining weeks.
- A family with Incapacity Benefit whose term isn't entered, if the
  disability premium depends on the term.

The model counts Widowed Parent's Allowance above £10 a week in Northern
Ireland. It leaves out war widow's pensions and Armed Forces compensation.
A mixed-age couple there with either of these, SDA, IIDB or Maternity
Allowance gets no pensioner premium, and none of the five counts. Other
mixed-age couples receive the premium. In 2025–26, with no other income or
additional premiums, £5,980 of SDA gives £10,727.60 instead of the
£12,043.20 obtained by counting SDA against £18,023.20. With £11,715.60 of
IIDB the model gives £7,521.80 instead of £6,307.60.

Under [regulation 40](https://www.legislation.gov.uk/uksi/1987/1967/regulation/40)
and [Schedule 9](https://www.legislation.gov.uk/uksi/1987/1967/schedule/9),
Income Support counts the claimant's and partner's SDA, Industrial Injuries
Disablement Benefit (IIDB) and Maternity Allowance in full. A child's own
benefits do not count. Paragraphs 6 to 9 exclude DLA, Attendance Allowance
and mobility supplements. Enter a mobility supplement included in `afcs`
as `war_pension_mobility_supplement`. This defaults to zero. Attendance
additions within a gross payment remain unidentified.

The model estimates Maternity Allowance weeks by dividing the annual total
by the year's flat weekly rate. More than 39 weeks implies multiple claims.
Totals above 52 full-rate weeks are spread over the year. Enter the actual
annual total and `maternity_allowance_weeks` for a lower rate.
Only paid weeks can lose their entire award to that payment. Other income
is treated as uniform across weeks. If both adults receive Maternity
Allowance, the model assumes both spells end together.

Under [Schedule 2 paragraphs 11 and 12](https://www.legislation.gov.uk/uksi/1987/1967/schedule/2),
adult SDA, either component of DLA or PIP, Armed Forces Independence Payment,
Attendance Allowance, certified blindness, long-term Incapacity Benefit or a
separately identified war pension mobility supplement qualifies the family
for one Income Support disability premium. Scottish Adult Disability Payment
qualifies through the shared premium from 2022. Enter
`incapacity_benefit_long_term` as 1 for long-term or 0 for short-term receipt.
If the distinction determines the premium and the term is unknown, the
previous means test applies. Where the pensioner premium applies, the
model counts the other payments even if the term is unknown. A child's
payment does not qualify. Under paragraph 11(1)(b)(ii), a partner's own
award only qualifies them below qualifying age. An older partner's
Attendance Allowance alone therefore leaves the ordinary couple earnings
disregard at £10 a week. For families qualifying for the disability
premium, [Schedule 8 paragraph 4](https://www.legislation.gov.uk/uksi/1987/1967/schedule/8/paragraph/4)
disregards up to £20 a week of net earnings separately from war pensions.

Otherwise, [Schedule 8 paragraphs 6 to 6B](https://www.legislation.gov.uk/uksi/1987/1967/schedule/8)
allow carers with a carer premium up to £20 a week of their own net earnings.
Two carers share that limit. An ordinary working partner can contribute up
to £5 within it. Couples retain at least their usual disregard, capped at
net earnings. These allowances do not stack with the lone-parent or disability
disregard. Regulation 38(11) prevents a self-employment loss from reducing
earnings from another job.

Paragraph 54 exempts the supplementary part of a war widow’s or widower’s
pension in full. Include it in `war_widows_pension` and enter that part
separately as `war_widows_supplementary_pension`. If omitted, it defaults
to zero and the whole pension counts before the paragraph 16 disregard.

Paragraph 16 disregards up to £10 a week from each adult's war disablement
pension, Armed Forces guaranteed income payment, war widow's or widower's
pension and Widowed Parent's Allowance. The last already enters taxable
benefit income. As in Pension Credit, `afcs` combines the first two payments,
which share one disregard unless the independently qualifying part is
entered in `afcs_guaranteed_income_payment`. Leave payments sharing the
paragraph 16(cc) disregard combined.

Paragraph 36 limits the family's combined disregard to £20 a week (£1,040
over 52 weeks). The model omits the student income disregards that share
this limit. Annual totals cannot identify the paragraph 37 exception for
same-source payments that fall in one week and cannot be assigned to their
due weeks.

## Universal Credit income treatment

Universal Credit counts a claimant's or assessed partner's Incapacity Benefit
(`incapacity_benefit`) and modeled SDA award (`sda`) as unearned income, reducing
the award pound for pound up to the maximum UC award. A positive `sda_reported`
input therefore counts the modeled maximum SDA amount less any overlapping
benefits, not the reported cash amount. Other benefit units' income and
same-unit nonclaimants' income remain outside the existing assessed-claimant
aggregation.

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
