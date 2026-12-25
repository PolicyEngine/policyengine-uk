# Cold Weather Payment

The Cold Weather Payment pays **£25 for each seven-day period of very cold
weather** between 1 November and 31 March to people on certain means-tested
benefits. DWP pays it in England and Wales, and the Department for Communities
pays it in Northern Ireland under matching regulations. Scotland was in the
scheme until winter 2021-22. PolicyEngine UK models it as
`cold_weather_payment`, for each benefit unit and year
([#435](https://github.com/PolicyEngine/policyengine-uk/issues/435)):

> amount (£25) × cold periods in the winter where the household lives × the
> number of payments due

One payment is due to the claimant or couple if they qualify. Another is due to
anyone else in the benefit unit, such as a grown-up child, who qualifies through
their own award of income-related Employment and Support Allowance.

The £25 (`gov.dwp.cold_weather_payment.amount`) comes from regulation 3 of
[SI 1988/1724][cwp-1988], and in Northern Ireland from
[SR 1988/368](https://www.legislation.gov.uk/nisr/1988/368/contents/made) as
amended by [SR 2010/351](https://www.legislation.gov.uk/nisr/2010/351/contents/made).

The model's year runs from April to March, so each winter falls inside one
model year: 2025 holds the winter of 1 November 2025 to 31 March 2026. Payment
follows a cold period by up to 14 working days, so money for late March can
arrive in April. The model counts it in the year of the cold period.

## Who qualifies

Regulation 1A sets the conditions. The model reads each one from the year's
awards and circumstances, as a stand-in for the days of the cold period.

| Route | Condition in the model |
| --- | --- |
| Pension Credit | Any award |
| Universal Credit, disabled child amount | Any award that includes the lower or higher amount, in work or not |
| Universal Credit, other | No claimant is employed or gainfully self-employed, and a claimant has limited capability for work or the family has a child under 5 |
| Income Support, income-based Jobseeker's Allowance | A child under 5; a disability, severe disability, enhanced disability or pensioner premium; or a child tax credit disability element |
| Income-related Employment and Support Allowance | The same, except the disability premium, or the person whose award it is belongs to the support group or the work-related activity group |
| Income-related Employment and Support Allowance of someone outside the couple | Their own award is in payment (`is_on_income_related_esa`) and they belong to the support group (`esa_includes_support_component`) |
| Support for Mortgage Interest | The input `winter_heating_payment_mortgage_interest_eligible` |

Regulation 1A(6) says that "the person" must be out of work.
[GOV.UK](https://www.gov.uk/cold-weather-payment/eligibility) and
[nidirect](https://www.nidirect.gov.uk/articles/cold-weather-payment) apply that
to both members of a couple. The model tests each person who is awarded
Universal Credit: both members of a couple who claim together, and only the
claimant where the partner can't be part of the claim
(`uc_is_ineligible_partner`). It measures a child's age
on 15 January, the middle of the winter. The child must count as part of the
family under the benefit being claimed. A foster child does not count under
either test. A child placed for adoption who is no longer looked after by a
local authority counts for Universal Credit. Income Support, income-based
Jobseeker's Allowance and income-related Employment and Support Allowance
exclude adoption placements too.

For each Universal Credit claimant, the model infers a contract of service or
an office from full-time or part-time employee status, positive wages, statutory
sick, maternity or paternity pay, or a declared full-year category A directorship.
These are annual indicators. Set `is_employed_or_holds_office` to true or false
to override them for the cold period, for example if a job ended before winter.
Gainful self-employment is tested separately. Neither restriction applies when
the award includes a disabled child amount.

A couple's income-related Employment and Support Allowance counts the group of
the member whose award it is. The model takes that to be the member who reports
it (`esa_income_reported`). Where both report one, or neither does because the
award was entered for the family (`esa_income`), it is the one who can be the
claimant. That member is under pensionable age, doesn't work beyond the
permitted limits, and has a partner who works less than 24 hours a week or is a
carer (`is_carer_for_benefits`), whose hours don't count. If that leaves both
members, or neither, the group of either counts where both report an award. An
award entered for the family then goes to the head of the benefit unit, or else
the elder. A member whose own award has ended (`esa_income_report_closed`) comes
after one whose award hasn't. The model doesn't use contributory Employment and
Support Allowance (`esa_contrib`) to decide whose an entered award is.

With no support group entered (`esa_includes_support_component`), the model puts
the person who has the award in it. It can't do that where the family's award is
entered as an amount while someone outside the couple reports an award of their
own, or where only `claimant_or_partner_esa_income` is entered, so enter the
support group in those cases.

The model leaves out:

- **Care homes and independent hospitals.** Regulation 1A(4) excludes most
  residents, and people in Abbeyfield homes and in the few places still
  provided under the Polish Resettlement Act 1947. The model covers private
  households.
- **Support for Mortgage Interest without an input.** The model doesn't work
  out who has the loan, so the route applies only where a user or dataset sets
  the input. Someone who also receives Pension Credit qualifies through that.
- **The work-related activity group without an input.** The model assumes that
  a person with an award of their own is in the support group, which qualifies.
  Set `winter_heating_payment_esa_work_related_activity_group` where the
  claimant or partner is in the other group. No input covers someone outside
  the couple who is in that group.
- **Other awards of someone outside the couple.** Their income-based Jobseeker's
  Allowance qualifies only with a premium or a young child, and the model
  doesn't work those out for them. The same goes for their Employment and
  Support Allowance if they are outside the support group.
- **Income-related Employment and Support Allowance that ended in 2026.** Awards
  ended in Great Britain on 1 July 2026 and in Northern Ireland on 1 October
  2026, before winter 2026-27. An award saved for a claimant with an appointee
  (`esa_income_appointee_saving`) goes on, and can still qualify.

## Cold periods

A period counts when the average temperature at the weather station for the
claimant's postcode is recorded as, or forecast to be, 0°C or below over seven
days in a row. The model knows the region but not the postcode, so
`gov.dwp.cold_weather_payment.periods` holds an average for each region: the
payments made for each eligible person over the winter. A count of 0.59 means
that some of the region's stations triggered and others didn't, and each
qualifying family in the model receives £14.75.

| Winter | North East | North West | Yorkshire | East Midlands | West Midlands | East of England | London | South East | South West | Wales | Northern Ireland |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2015-16 | 0.03 | 0.02 | 0.01 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | not found |
| 2016-17 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.15 | 0.11 | 0.00 | not found |
| 2017-18 | 1.69 | 1.10 | 1.37 | 1.02 | 1.17 | 1.00 | 1.00 | 1.00 | 0.80 | 1.35 | not found |
| 2018-19 | 1.33 | 0.20 | 0.40 | 0.03 | 0.11 | 0.00 | 0.00 | 0.15 | 0.01 | 0.27 | not found |
| 2019-20 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2020-21 | 1.10 | 0.77 | 1.18 | 1.03 | 1.01 | 1.00 | 1.00 | 0.75 | 0.29 | 0.56 | 0.19 |
| 2021-22 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2022-23 | 2.32 | 1.60 | 1.58 | 1.24 | 1.08 | 2.31 | 1.00 | 1.53 | 1.40 | 1.25 | 0.62 |
| 2023-24 | 1.30 | 0.76 | 0.39 | 0.06 | 0.08 | 0.23 | 0.00 | 0.15 | 0.00 | 0.26 | 0.16 |
| 2024-25 | 0.21 | 0.68 | 0.38 | 0.19 | 0.92 | 0.49 | 0.00 | 0.24 | 0.01 | 0.03 | not found |
| 2025-26 | 1.00 | 0.59 | 0.22 | 0.18 | 0.17 | 0.84 | 0.00 | 0.20 | 0.11 | 0.27 | not found |
| Average, used from 2026-27 | 0.82 | 0.52 | 0.50 | 0.34 | 0.41 | 0.53 | 0.27 | 0.38 | 0.25 | 0.36 | 0.19 |

A home in Scotland gets no payment from winter 2022-23, even with a number of
periods entered: `gov.dwp.cold_weather_payment.scotland_in_scheme` is false from
then. Scotland's counts were 0.33, 0.08, 2.08, 1.00, 0.02, 2.12 and 0.03 in the seven
winters from 2015-16 to 2021-22, and are zero after that.

**England.** Table 3 of DWP's
[Cold Weather Payment estimates][cwp-stats] gives the triggers and the eligible
people at each weather station. Station areas don't follow regional boundaries.
DWP also publishes each station's postcode districts, so the counts divide a
station's eligible people between regions in proportion to the 2021 Census
output areas in those districts
([ONS lookups](https://geoportal.statistics.gov.uk/)). Added back up, the
regional figures give England's published payments to within 0.3% in every
winter with more than 20,000 of them.

**Wales and Scotland.** Table 1 gives payments and eligible people for each
country.

**Northern Ireland.** The Department for Communities publishes the number of
awards in its annual reports on the Social Fund (none in 2019-20 and 2021-22,
31,327 in 2020-21, 102,602 in 2022-23 and
[26,397 in 2023-24](https://www.communities-ni.gov.uk/publications/annual-report-social-fund-2023-2024))
but not the number of eligible people. The counts divide the awards by the
166,000 customers paid when all five weather stations triggered in
[January 2010](https://archive.niassembly.gov.uk/record/wms2009/090111wms01.htm),
the only published figure found for the whole of Northern Ireland. That figure
is old, so these counts are rougher than the others.

**Not checked.** The counts were worked out from these sources for the model. No
reader has checked them, for any winter, against the departments' tables.

**Other winters.** Every other winter from 2015-16 takes the plain average of
the region's counts in the table: eleven winters in England and Wales, and five
in Northern Ireland. The average makes no allowance for a changing climate. The
table starts in 2015-16, the first winter the model covers; DWP's figures for
2010-11 to 2014-15 aren't used. The winter of 2026-27 isn't over, so it takes
the average too. Replace the average with the actual count each April, when DWP publishes the season's
final tables.

### A cold or a mild winter

Spending varies a lot from winter to winter, so set the counts yourself to study
a particular one. This gives every region the same number of cold periods:

```python
from policyengine_uk import Simulation

regions = [
    "NORTH_EAST",
    "NORTH_WEST",
    "YORKSHIRE",
    "EAST_MIDLANDS",
    "WEST_MIDLANDS",
    "EAST_OF_ENGLAND",
    "LONDON",
    "SOUTH_EAST",
    "SOUTH_WEST",
    "WALES",
    "NORTHERN_IRELAND",
]
cold_periods = 2  # 0 for a winter with no triggers
reform = {
    f"gov.dwp.cold_weather_payment.periods.{region}": {
        "2026-01-01.2026-12-31": cold_periods
    }
    for region in regions
}
simulation = Simulation(situation=situation, reform=reform)
```

The winter of 2022-23 had the most payments for each eligible person in the
table, so its row suits a cold winter that varies by region. No station outside Scotland triggered in 2019-20
or 2021-22. For one household,
enter `cold_weather_payment_periods` instead.

## Household income and means tests

The payment counts in `household_benefits`, `household_net_income`,
`gov_spending` and the HBAI income measures, as Scotland's Winter Heating
Payment does. It also counts in `hbai_benefits`, because it is a social security
benefit paid from the Social Fund. DWP's
[HBAI methodology report](https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2025/households-below-average-income-background-information-and-methodology-report-fye-2025)
names Winter Heating Payment among the payments it imputes but doesn't mention
this one.

No means test counts it. The regulations leave out social fund payments made
under Part 8 of the Social Security Contributions and Benefits Act 1992:

- Pension Credit, [regulation 15(1)(i)](https://www.legislation.gov.uk/uksi/2002/1792/regulation/15);
- Housing Benefit, [Schedule 5 paragraph 31](https://www.legislation.gov.uk/uksi/2006/213/schedule/5) and, at pension age, [regulation 29(1)(j)(ix)](https://www.legislation.gov.uk/uksi/2006/214/regulation/29);
- Income Support, [Schedule 9 paragraph 31](https://www.legislation.gov.uk/uksi/1987/1967/schedule/9);
- Jobseeker's Allowance, [Schedule 7 paragraph 33](https://www.legislation.gov.uk/uksi/1996/207/schedule/7);
- Employment and Support Allowance, [Schedule 8 paragraph 35](https://www.legislation.gov.uk/uksi/2008/794/schedule/8).

Universal Credit counts only the unearned income that
[regulation 66](https://www.legislation.gov.uk/uksi/2013/376/regulation/66)
lists, and this payment isn't on the list.

## Scotland

Winter Heating Payment replaced the Cold Weather Payment in Scotland from winter
2022-23, when regulation 1A(8) limited the scheme to homes in England and Wales.
It pays one flat amount a year (£62.00 from April 2026) whatever the weather,
and the model has it as `winter_heating_payment`. Pension Age Winter Heating
Payment, which replaced Winter Fuel Payment there, is separate
(`pension_age_winter_heating_payment`).

The 2021-22 cutoff applies only to Cold Weather Payment. In later Scottish
winters, who holds an income-related Employment and Support Allowance award
entered for a couple can still affect other results. For example, an award
without a support component can change which partner the model treats as
having limited capability for work-related activity under Universal Credit.

## References

- [The Social Fund Cold Weather Payments (General) Regulations 1988 (SI 1988/1724)][cwp-1988].
- [The Social Fund (Cold Weather Payments) (General) (Amendment) Regulations (Northern Ireland) 2010 (SR 2010/344)](https://www.legislation.gov.uk/nisr/2010/344/contents), which set regulation 1A for Northern Ireland.
- DWP, [Cold Weather Payment statistics][cwp-stats].
- Scottish equivalent: [The Winter Heating Assistance (Low Income) (Scotland) Regulations 2023 (SSI 2023/16)](https://www.legislation.gov.uk/ssi/2023/16/contents).

[cwp-1988]: https://www.legislation.gov.uk/uksi/1988/1724
[cwp-stats]: https://www.gov.uk/government/collections/social-fund-cold-weather-payments
