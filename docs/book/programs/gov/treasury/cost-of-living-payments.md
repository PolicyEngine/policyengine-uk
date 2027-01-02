# Cost-of-Living Payments and Energy Bills Rebate

In response to the 2021-23 cost-of-living crisis the UK government
announced two distinct one-off support packages. Both are modelled in
PolicyEngine UK under `gov.treasury.*` and count in household net income
and in [`gov_spending`](https://github.com/PolicyEngine/policyengine-uk/blob/main/policyengine_uk/variables/gov/gov_spending.py).
Both also count in HBAI household net income, the income behind the poverty
statistics, though under different HBAI headings (see below).

## Energy Bills Rebate (winter 2022)

Announced by the Chancellor in February 2022 to help households with the
spike in domestic energy prices. Two strands:

- **£150 Council Tax Rebate** for households in Council Tax bands A–D in
  England, a one-off in 2022-23. Households qualified on their band on 1
  April 2022. The guidance asked billing authorities to pay from April and
  set 30 September 2022 as the deadline for the payments the government
  would reconcile (paragraph 7). Scottish councils paid the Cost of Living
  Award and Welsh councils the Cost of Living Support Scheme, £150 each, to
  bands A–D and to Council Tax Reduction recipients in any band. Scottish
  councils tested receipt on 14 February 2022 and Welsh councils on 15
  February 2022. The model reads `council_tax_reduction` for the whole year.
  Councils in all three nations also paid band E homes they charged at band
  D under the disabled band reduction. The model pays those homes when
  `has_council_tax_disabled_band_reduction` is supplied. In Scotland, the
  model withholds the band award for a non-exempt home if every adult
  explicitly reports no council tax liability, unless any family reports
  `in_specified_or_temporary_accommodation` for 2022–23 or for 2021–22, the
  year that holds 14 February 2022, or the entries for 2021–22 show a
  resident who was liable, an owner in bands A to D, a council tax bill,
  Council Tax Reduction or an exempt home
  (paragraphs 10, 12, 16 and 31). Keeping the award for a refuge or
  temporary accommodation approximates the separate route for those and for
  Housing Support Services on 14 February 2022 (Circular 2/2022,
  paragraph 18). The model only
  preserves an existing band award and cannot identify everyone receiving
  housing support. In Scotland, Council
  Tax Reduction includes the separate one for bands E to H (regulation 14A;
  SSI 2016/253) and second adult rebate for excluded working-age students.
  Other second adult rebates require a direct `council_tax_reduction` entry. Northern
  Ireland levies domestic rates, not
  council tax, and had no Council Tax Rebate, so the model pays none there
  whatever the household's council tax band (the enhanced FRS gives every
  Northern Ireland household band A, the default policyengine-uk-data
  assigns when the FRS records no band).
- **Energy Bills Support Scheme**, a £400 discount on domestic electricity
  bills in Great Britain, paid in six monthly instalments from October 2022
  to March 2023 (£66 for two months, then £67). Announced in February 2022
  as a repayable £200, it became a £400 grant in the May 2022 support
  package. Northern Ireland paid £600 in one go from January 2023: £400 of
  support and a £200 Alternative Fuel Payment, to each domestic electricity
  customer on 2 January 2023, whatever fuel the household heats with (EBSS
  AFP NI Direction, 23 December 2022, paragraph 3 and footnote 1). The model
  leaves out Great Britain's £200 Alternative Fuel Payment, which suppliers
  paid on electricity meters the government listed in areas off the gas grid.

PolicyEngine models these via:

- `energy_bills_rebate` (Household, YEAR) = `ebr_council_tax_rebate` +
  `ebr_energy_bills_credit` + `ebr_alternative_fuel_payment`
- Parameters at `parameters/gov/treasury/energy_bills_rebate/`:
  - `energy_bills_credit_monthly.yaml` — the Great Britain monthly
    instalments
  - `energy_bills_credit_northern_ireland.yaml` — the Northern Ireland
    £400 in January 2023
  - `alternative_fuel_payment_northern_ireland.yaml` — the Northern Ireland
    £200 Alternative Fuel Payment, paid with the £400
  - `energy_bills_credit.yaml` — a yearly top-up, zero by default, kept for
    reforms
  - `council_tax_rebate/bands.yaml` — qualifying CT bands (A–D)
  - `council_tax_rebate/council_tax_reduction_countries.yaml` — countries
    whose councils also paid Council Tax Reduction recipients in any band
    (Scotland and Wales)
  - `council_tax_rebate/amount.yaml` — £150 in 2022-23 and nothing in any
    other year

`ebr_energy_bills_credit` sums the monthly instalments within each calendar
year, so a Great Britain household on the scheme throughout gets £199 in
2022 and £201 in 2023, while HBAI counts the whole £400 in 2022-23. Each
month takes the scheme of the household's `country` in that calendar year.
A situation that sets Northern Ireland for 2022 only therefore gets the
Great Britain credit from January to March 2023, and no Alternative Fuel
Payment, because `country` is not carried forward and defaults to England.

HBAI classifies both strands as miscellaneous income, not state support,
and DWP imputes receipt because the FRS did not ask about them. So
`energy_bills_rebate` is in `hbai_household_net_income` but not in
`hbai_benefits`. No FRS income field behind `miscellaneous_income` holds
the rebates, so the model counts them once.

HBAI income takes the same calendar-year sum as household net income and
government spending. A Great Britain household in bands A to D on the
scheme throughout gets £349 in 2022 and £201 in 2023, where HBAI counts
£550 in 2022-23. A Northern Ireland household gets nothing in 2022 and £600
in 2023, though its main rollout began on 16 January 2023, in 2022-23.
The direction set 31 March 2023 as the normal deadline for providing it, and
let suppliers reissue vouchers and cheques that customers could redeem until
30 June 2023 (paragraph 12(b)). Summing the
credit by financial year would move all three measures together. `epg_subsidy` sums the Energy Price Guarantee by
calendar year in the same way; it counts in household net income and
government spending but not in HBAI income. The model keeps one timing for
both schemes for now.

### Great Britain's Alternative Fuel Payment

Electricity suppliers in Great Britain paid £200 to 1,842,760 customers,
£368.6 million in all ([DESNZ supplier data](https://www.gov.uk/government/publications/alternative-fuel-payment-gb-payments-made-by-electricity-suppliers-to-customers)),
and local authorities paid 89,750 more through the Alternative Fund
([DESNZ applications data](https://www.gov.uk/government/publications/energy-bills-support-scheme-alternative-fund-gb-ni-and-alternative-fuel-payment-alternative-fund-applications-made-by-customers)).
The model leaves out both, so it understates 2023 income and government
spending by about £387 million. The omission affects 2023 alone.

Suppliers paid whoever held the account, at the start of 1 February 2023, for
each electricity meter the Secretary of State named ([direction](https://assets.publishing.service.gov.uk/media/63ceba6fe90e071bac7eadce/alternative-fuels-payment-gb-ministerial-direction.pdf),
paragraph 6). The department built that list from postcodes not connected to
the gas grid and removed areas with high use of electric heating
([interim evaluation](https://www.gov.uk/government/publications/domestic-energy-affordability-support-schemes-in-great-britain-interim-evaluation),
page 54).

Spending on liquid and solid fuels does not pick out the households on that
list. In the Living Costs and Food Survey, about a third of Great Britain
households buying these fuels have gas central heating, and more than a third
of households with oil, solid fuel, calor gas or other gas central heating
report no purchase. The enhanced FRS 2023-24 carries neither
`liquid_fuel_consumption` nor
`solid_fuel_consumption`. PolicyEngine's Microcosm dataset carries both from
2024, and its 842,000 Great Britain households with spending on either fall 54%
short of DESNZ's count. None of the model's datasets with a 2023 year records a
household's heating fuel or gas connection.

## Household Energy Payment (2026-27)

Budget 2026 (paragraph 6.24) announced a one-off £100 Household Energy Payment
for households in council tax bands A to D in England, and the [Welsh
Government](https://www.gov.wales/household-energy-payment-scheme-wales-2026)
announced its matching £100 Household Energy Payment Scheme for households in
bands A to D in Wales plus all Welsh Council Tax Reduction recipients (bands A
to I) and homes with a disabled band reduction, with local authorities
delivering both schemes from January 2027. The [Scottish
Government](https://www.gov.scot/news/support-with-energy-costs-2/) announced
a £100 council tax credit for households in bands A to D and Council Tax
Reduction recipients in any band. Its
[guidance](https://www.gov.scot/publications/local-government-finance-circular-11-2026-gbp100-energy-payment-guidance-for-local-authorities/)
bases eligibility on circumstances on 30 November 2026 and asks councils to
credit 2026-27 council tax accounts as far as possible, with the scheme
closing by 31 July 2027. The model puts the whole credit in 2026-27.
PolicyEngine models all three in `household_energy_payment` (Household, YEAR),
with parameters at `parameters/gov/treasury/household_energy_payment/`:

- `amount.yaml`: £100 in model year 2026 (6 April 2026 to 5 April 2027),
  zero otherwise
- `bands.yaml`: qualifying bands (A to D)
- `countries.yaml`: qualifying countries at baseline (England, Wales
  and Scotland)
- `council_tax_reduction_countries.yaml`: countries whose local authorities
  also pay Council Tax Reduction recipients in any band (Wales and Scotland)

It counts in `household_benefits` and `gov_spending`, as the Energy Bills
Rebate does, and in `hbai_household_net_income`: HBAI counted the 2022 Council
Tax Rebate and the Energy Bills Support Scheme as miscellaneous income ([HBAI
quality and methodology report FYE
2023](https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2023/households-below-average-income-series-quality-and-methodology-information-report-fye-2023)).
All three devolved governments receive a Barnett share from Budget 2026: Wales
and Scotland run their own £100 schemes (modelled above), and the model omits
Northern Ireland's Home Heating Oil Support Scheme because no dataset records
a household's heating fuel. It also omits the local-authority discretionary
funds (£100 million in England and £8 million in Wales).

An optional reform, `gov.contrib.scotland.household_energy_payment` (off at
baseline), replaces the current-law payment in Scotland with its own amount
and highest band. It pays Council Tax Reduction recipients in higher bands
only if `include_council_tax_reduction_recipients` is also switched on.

The payment goes to the householder [liable for council tax on their main
home](https://www.gov.uk/government/news/what-the-autumn-budget-2026-means-for-your-energy-bills),
including most households exempt from council tax in England; Wales excludes
exempt dwellings from its main scheme and directs local authorities to support
eligible exempt groups through its £8 million discretionary fund. Scotland
includes some exempt households: in any band where all occupants are under 18,
care leavers or severely mentally impaired, or the resident is away giving or
receiving care, and in bands A to D where the exemption is for students. The
model withholds Scotland's current-law band payment for a non-exempt home
when every adult explicitly reports no council tax liability. Temporary
accommodation does not override this check in 2026–27. A liable adult or
an adult's omitted answer preserves the band payment. The model does not check
landlord liability in England or Wales or apply all exemption rules.
Survey data cover main homes only. When
`has_council_tax_disabled_band_reduction` is supplied, it pays a band E home
charged at band D in England and Scotland, and a home in any band in Wales.
Above band D, a Scottish exemption alone does not trigger a payment in
the model.

Scotland tests receipt of Council Tax Reduction on 30 November 2026. The model
reads `council_tax_reduction` for the whole year, so it also pays a household
in bands E to H whose reduction ended before that date or began after it. The
variable includes Scotland's separate reduction for bands E to H (SSI 2021/249
regulations [14](https://www.legislation.gov.uk/ssi/2021/249/regulation/14) and
[79(2)](https://www.legislation.gov.uk/ssi/2021/249/regulation/79)). It also
includes second adult rebate for excluded working-age students. A Scottish
household in band E or above relying solely on another second adult rebate
misses the payment, even if its
award is reported in `council_tax_benefit_reported`, because the model replaces
that report with its own calculation. Entering `council_tax_reduction` directly
pays it. In a simulation of several households, enter it for each of them or run
that household alone: the model reads zero for a household without an entry.
 `council_tax_band` defaults to band D, so a
household whose survey record has no band qualifies.

## Cost-of-Living Payments (2022-23 and 2023-24)

The model pays two successive packages through the household variable
`cost_of_living_support_payment`, with parameters at
`gov/treasury/cost_of_living_support/`. The variable returns the **sum** of
three strands: the means-tested payment to each benefit unit, the disability
payment to each person and the pensioner payment to each person with a Winter
Fuel Payment.

| Strand | 2022-23 | 2023-24 | Qualifying benefits |
|--------|---------|---------|---------------------|
| Means-tested CoL Payment | £650 (two instalments) | £900 (three instalments) | Universal Credit, Pension Credit, income-based JSA, income-related ESA or Income Support; or Child Tax Credit or Working Tax Credit and none of those (an award of at least £26 for the year in 2022-23) |
| Pensioner CoL Payment    | £300, or £150 on a shared payment | £300, or £150 on a shared payment | Winter Fuel Payment recipients |
| Disability CoL Payment   | £150 | £150 | DLA, PIP, Attendance Allowance, Armed Forces Independence Payment, Adult Disability Payment or Child Disability Payment |

From 2024-01-01 the amounts read zero, so the one-off payments don't
extrapolate forward. The amounts also read zero before 2022, so although the
model carries each parameter's earliest value back to 2015, it pays nothing
in 2015-16 to 2021-22.

### How PolicyEngine computes the payment

Under the Social Security (Additional Payments) Acts 2022 and 2023, the
Secretary of State and HMRC pay the means-tested payment to each "person",
meaning an individual or a couple (section 1(6) of the 2022 Act, section 1(9)
of the 2023 Act), and the Secretary of State pays the disability payment to
each individual (section 5(1)). Regulations add the pensioner payment to each
person's Winter Fuel Payment ([SI 2022/813](https://www.legislation.gov.uk/uksi/2022/813/regulation/2/made)
and [SI 2023/549](https://www.legislation.gov.uk/uksi/2023/549/regulation/2/made)).
These variables model the payments:

- `cost_of_living_means_tested_payment` (benefit unit) pays
  `means_tested_households.amount` to a benefit unit with any of
  `means_tested_households.qualifying_benefits` (section 1(1) and (3)), or
  with none of them and a yearly award of either credit in
  `means_tested_households.qualifying_tax_credits` that reaches
  `means_tested_households.minimum_tax_credit_award` (section 1(2)).
  Parliament set that minimum at £26 for 2022-23 (section 2(2) of the 2022
  Act) and set none for 2023-24 (section 3(1) of the 2023 Act). A unit with
  both a benefit and a tax credit gets one payment.
- `cost_of_living_payment_february_2023_award` (benefit unit) is an optional
  input for the first 2023-24 payment, described below.
- `cost_of_living_disability_payment` (person) pays `disabled.amount` to a
  person with any of `disabled.qualifying_benefits`.
- `cost_of_living_pensioner_payment` (person) pays `pensioners.amount` with a
  full Winter Fuel Payment and `pensioners.shared_fraction` of it with a
  shared one. The model approximates qualifying-week benefit receipt with
  annual receipt when calculating Winter Fuel Payments. Enter each person's
  `winter_fuel_payment` if receipt differed in the qualifying week. A single
  positive entry gives one full increase, even for £100 or £150. With two
  or more recipients, £100 and £150 establish sharing even if a relevant
  benefit was paid earlier in the year. An entered £200 is shared for
  someone aged 80 or over by the end of the qualifying week who lives
  with a recipient under 80.
  Two unrelated people sharing £100 each get £150 each, the same £300
  total as one full increase. The household gains over a single £300
  payment only when the individual increases sum to more than £300.
- `cost_of_living_support_payment` (household) adds all three. If the
  household has a positive entered Winter Fuel Allowance without individual
  awards, it adds `pensioners.amount` once and assigns it to no individual.
  A zero allowance rules out the increase for everyone in the household.

So a household with a pensioner couple on Pension Credit and an adult son on
Universal Credit gets two means-tested payments, and a couple both on PIP
gets two disability payments. The strands stack: a pensioner on Pension
Credit and Attendance Allowance with a Winter Fuel Payment collects all
three.

The first of the three 2023-24 payments, £301, goes to a benefit unit with an
award in the month ending on 25 February 2023 (section 1 of the 2023 Act and
[SI 2023/361](https://www.legislation.gov.uk/uksi/2023/361/made)), before the
year starts. `means_tested_households.decided_before_year` holds that amount,
and `cost_of_living_payment_february_2023_award`, entered for 2023, says
whether the benefit unit had such an award:

| Award in 2023-24 | Not entered | `HAD_NO_AWARD` | `HAD_AWARD` |
|---|---:|---:|---:|
| Yes | £900 | £599 | £900 |
| No | £0 | £0 | £301 |

With nothing entered, the model assumes that a benefit unit with an award in
2023-24 had one in February 2023 too, and that one without did not. For that
award it takes no account of anything entered for 2022.

An award of £0 doesn't count, so such a unit is `HAD_NO_AWARD`: Universal Credit
and the other benefits must come to at least a penny (section 2 of the 2023 Act),
and a tax credit must have been paid (section 3).

Otherwise, the model holds yearly amounts, so it tests receipt of each benefit
and tax credit over the year rather than in the month ending with each
qualifying day. For 2022–23 it compares each tax credit's yearly award with the
£26 minimum. It has no variables for the other disability benefits that Parliament
listed in section 5(2) (constant attendance allowance and the mobility
supplement), so it pays no disability payment to someone who gets only those.

## References

- [HMT/DWP, May 2022 cost-of-living support package announcement](https://www.gov.uk/government/news/millions-of-most-vulnerable-households-will-receive-1200-of-help-with-cost-of-living)
- DWP, [Cost-of-Living Payments 2023-24 guidance](https://www.gov.uk/guidance/cost-of-living-payments-2023-to-2024) (means-tested, pensioner and disability strands).
- HMT, [Energy Bills Support Scheme](https://www.gov.uk/government/publications/the-energy-bills-support-scheme-explainer) and [Council Tax Energy Rebate](https://www.gov.uk/government/publications/the-council-tax-rebate-2022-23-billing-authority-guidance).
- Scottish Government, [Local Government Finance Circular 2/2022](https://www.gov.scot/publications/local-government-finance-circular-2-2022-guidance-to-local-authorities-april-2022-cost-of-living-award/) (Cost of Living Award).
- Welsh Government, [Cost of Living Support Scheme guide for local authorities](https://www.gov.wales/cost-living-support-scheme-guide-local-authorities-html).
- Welsh Government, [Household Energy Payment Scheme for Wales 2026](https://www.gov.wales/household-energy-payment-scheme-wales-2026).
- Scottish Government, [Local government finance circular 11/2026: £100 energy payment guidance for local authorities](https://www.gov.scot/publications/local-government-finance-circular-11-2026-gbp100-energy-payment-guidance-for-local-authorities/).
- [The Council Tax Reduction (Scotland) Amendment (No. 2) Regulations 2016](https://www.legislation.gov.uk/ssi/2016/253/made) (Council Tax Reduction for bands E to H).
- DWP, [HBAI quality and methodology information report, FYE 2023](https://www.gov.uk/government/statistics/households-below-average-income-for-financial-years-ending-1995-to-2023/households-below-average-income-series-quality-and-methodology-information-report-fye-2023) (treatment of the cost-of-living support schemes in HBAI income).
- House of Commons Library briefing [CBP-9501 — Cost of Living Payments and the energy crisis](https://commonslibrary.parliament.uk/research-briefings/cbp-9501/).
- [Social Security (Additional Payments) Act 2022](https://www.legislation.gov.uk/ukpga/2022/38), sections 1 to 5 (the 2022-23 means-tested and disability payments).
- [Social Security (Additional Payments) Act 2023](https://www.legislation.gov.uk/ukpga/2023/7), sections 1 to 5 (the 2023-24 means-tested and disability payments).
