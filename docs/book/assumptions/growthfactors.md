# Economic assumptions

```{note}
We project economic variables using year-over-year growth rates stored in `parameters/gov/economic_assumptions/yoy_growth.yaml`. We generate index values from these rates to update household variables. We source all values from the OBR's long-term economic determinants and Economic and Fiscal Outlook ([October 2026](https://obr.uk/efo/economic-and-fiscal-outlook-october-2026/)) unless we specify otherwise. The long-term determinants provide extended forecasts beyond the standard forecast horizon.
```

## Consumer price index

```{important}
We use the OBR's CPI projections to drive most benefit and consumption variables.
```

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 9.1% | 7.3% | 2.5% | 3.4% | 3.1% | 3.4% | 2.1% | 2.1% | 2.0% | 2.0% |

In household situations, statutory maternity and paternity pay and reported Maternity Allowance apply only to the year entered. If a payment crosses 6 April, enter each year’s share and its weeks separately. Only dataset projections uprate these payments into later years.

We apply CPI to these variables:
- Reported benefits, apart from the reported council tax reduction under Council tax below– `carers_allowance_reported`, `child_benefit_reported`, `child_tax_credit_reported`, `esa_contrib_reported`, `esa_income_reported`, `housing_benefit_reported`, `iidb_reported`, `incapacity_benefit_reported`, `income_support_reported`, `jsa_contrib_reported`, `jsa_income_reported`, `maternity_allowance_reported`, `pension_credit_reported`, `sda_reported`, `state_pension_reported`, `universal_credit_reported`, `winter_fuel_allowance_reported`, `working_tax_credit_reported`
- All consumption categories EXCEPT energy– `alcohol_and_tobacco_consumption`, `clothing_and_footwear_consumption`, `communication_consumption`, `education_consumption`, `food_and_non_alcoholic_beverages_consumption`, `health_consumption`, `household_furnishings_consumption`, `housing_water_and_electricity_consumption`, `miscellaneous_consumption`, `recreation_consumption`, `restaurants_and_hotels_consumption`, `transport_consumption`

`domestic_energy_consumption`, `electricity_consumption` and `gas_consumption` are deliberately excluded. The data build calibrates them to NEED mean kWh and converts to pounds at Ofgem Q2 2026 unit rates, so the stored values already carry FY26/27 price levels; uprating them from the dataset's data year would re-apply price changes that are already included. See PolicyEngine/policyengine-uk#1867. A dataset that declares its energy price year instead projects them with household electricity and gas price indices (`gov.economic_assumptions.energy_prices`): ONS CPI prices to the latest outturn, then the OBR's utilities inflation forecast, holding VAT on electricity at 5% so the VAT formulas apply any change in the rate. See the economic assumptions README. `liquid_fuel_consumption` and `solid_fuel_consumption` (heating oil, LPG, coal and wood) are not covered by Ofgem's price cap, so they are CPI-uprated from the data year like other LCFS spending.

- Other variables– `afcs_reported`, `armed_forces_independence_payment`, `bsp_reported`, `bus_fare_spending`, `bus_fare_spending_reported`, `childcare_expenses`, `company_car_capital_contributions`, `company_car_list_price`, `company_car_private_use_payments`, `free_school_fruit_veg`, `free_school_meals`, `free_school_milk`, `local_bus_uncapped_single_fare`, `maintenance_expenses`, `statutory_maternity_pay`, `statutory_paternity_pay`, `statutory_sick_pay`, `state_pension`, `war_widows_pension_reported`, `widowed_parents_allowance_reported`

`bsp_reported` stays nominally flat when a dataset explicitly supplies both
`war_widows_pension_reported` and `widowed_parents_allowance_reported` in
the same source year, including all-zero columns. Datasets with either
column missing and household situations retain CPI uprating. See the
[bereavement-benefit split guide](https://github.com/PolicyEngine/policyengine-uk/blob/main/docs/engineering/skills/dataset-sources.md#bereavement-benefit-split).

## Road fuel volume

We use HMRC road-fuel clearances and OBR-implied forecast volumes for petrol and diesel spending, because PolicyEngine converts these spending fields into litres by dividing by pump prices.

| Fiscal year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 6.3% | -0.6% | -0.1% | -1.3% | -2.3% | -3.1% | -4.0% | -4.1% | -5.6% | -6.6% |

We apply this to: `diesel_spending`, `petrol_spending`

The pump prices that turn spending into litres (`household.consumption.fuel.prices.petrol` and `.diesel`) are DESNZ calendar-year averages (Quarterly Energy Prices tables 4.1.1 and 4.1.2), the same basis Microcosm UK uses to price household fuel spending. The spending growth rates (`petrol_spending_litre_proxy`, `diesel_spending_litre_proxy`) are derived from those prices, so that weighted litres follow the volume path above: (1 + growth) = (1 + volume growth) × price<sub>t</sub> / price<sub>t−1</sub> ÷ (1 + population growth). Whenever the prices change, re-derive the growth rates; a test checks that they match.

## Benefit uprating (September CPI)

Most benefit rates rise each April by the CPI 12-month rate for the
September before, as in the annual review under Social Security
Administration Act 1992 s150 ([written statement HCWS1101](https://questions-statements.parliament.uk/written-statements/detail/2025-11-26/hcws1101):
3.8% for April 2026). Published September figures come from ONS series D7G7
(3.5% for September 2026, which sets April 2027); later years use the OBR's
September CPI forecast and, after the EFO horizon, calendar-year CPI. Each
figure is rounded to 0.1 percentage points, and a fall in prices leaves rates
unchanged. Parameters with `uprating: gov.benefit_uprating_cpi` rise by these
rates after their last published value.

## Average earnings

```{note}
We apply the OBR's wage growth forecasts to employment-related variables.
```

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 6.1% | 6.2% | 5.1% | 4.1% | 3.7% | 3.0% | 2.1% | 2.3% | 2.5% | 2.6% |

We use average earnings for these variables: `defined_benefit_pension_input_amount`, `employee_pension_contributions`, `employer_pension_contributions`, `employment_income`, `employment_income_before_lsr`, `pension_contributions_via_bonus_sacrifice`, `pension_contributions_via_salary_sacrifice`, `pension_contributions_via_salary_sacrifice_pre_2015`, `personal_pension_contributions`, `student_loan_repayments`

The map leaves out `employee_pension_contributions_reported`, so we hold a stored value flat to 2030 and grow it with average earnings from 2031.

### Newly assigned student loan plans

Dataset projection holds ages fixed, so a person of a given age represents a
later university intake in each projected year. When projection adds a loan
to a tertiary-educated person without one, it uses current household region
as a proxy for the funding nation, because the dataset does not record the
funding agency. This proxy cannot identify people who moved between nations.

The [official repayment-plan rules](https://www.gov.uk/repaying-your-student-loan/which-repayment-plan-you-are-on)
give SAAS borrowers Plan 4 and Student Finance Northern Ireland borrowers
Plan 1. For undergraduate loans, England uses Plan 1 before the 2012 intake,
Plan 2 for 2012–2022, and Plan 5 from 2023; Wales uses Plan 1 before 2012 and
Plan 2 from 2012. New assignments follow these routes; an unknown region
leaves the person without an assigned loan. New holders from the 2023 and
later intakes are added only in England: Plan 5 is the only plan that did not
exist in the base year, while the other nations' plans for those intakes are
already in the data. Plan 1 loans first paid before September 2006 (the 2005
and earlier intakes) are written off at 65, later ones about 29 years after
the course started. Take-up stays at a fixed 40%
probability with a draw keyed on person ID, unless the dataset supplies
`would_claim_student_loan`. These routes and the write-off
ages decide only which new loans we assign. Existing holders keep their
recorded plan and repayment, because the data hold no course or repayment
dates that could establish a new plan or a cancellation.

## Lagged average earnings

We lag earnings growth by one year and use that to uprate housing service charges, including ground rent (`housing_service_charges`).

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 5.9% | 6.1% | 6.2% | 5.1% | 4.1% | 3.7% | 3.0% | 2.1% | 2.3% | 2.5% |

## Per capita GDP

We derive these rates as calendar-year nominal GDP growth from the OBR's October 2026 EFO divided by population growth: (1 + GDP growth) / (1 + population growth) − 1.

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 10.0% | 5.2% | 4.0% | 4.6% | 4.0% | 3.1% | 3.4% | 3.6% | 3.4% | 3.3% |

We use per capita GDP for these variables: `benunit_reported_capital`, `cash_isa`, `cash_isa_balance`, `consumer_debt`, `corporate_wealth`, `directly_held_shares`, `dividend_income`, `gross_financial_wealth`, `household_lifetime_isa_balance`, `income_not_otherwise_charged`, `individual_savings_account_dividend_income`, `lifetime_isa_balance`, `lump_sum_income`, `maintenance_income`, `miscellaneous_income`, `miscellaneous_income_from_overseas_pensions`, `miscellaneous_income_from_royalties`, `miscellaneous_income_from_trusts`, `mortgage_capital_repayment`, `mortgage_debt`, `net_financial_wealth`, `non_residential_property_purchased`, `non_residential_property_secured_debt`, `non_residential_property_value`, `other_property_value`, `other_residential_property_secured_debt`, `overseas_property_value`, `owned_company_capital`, `owned_company_holding_value`, `owned_company_trade_assets`, `owned_land`, `owned_land_secured_debt`, `pension_credit_reported_capital`, `pension_income`, `private_pension_wealth`, `private_transfer_income`, `property_income`, `property_rental_income`, `rent_paid_as_boarder`, `rent_paid_as_lodger`, `savings`, `spousal_maintenance_income`, `stocks_and_shares_isa`, `stocks_and_shares_isa_balance`, `student_loan_balance`, `sublet_income`, `uc_reported_capital`, `unit_and_investment_trusts`

## Capital gains

By default we grow capital gains at the per capita GDP rates above. A simulation can supply a versioned projection of aggregate gains instead, and we convert it to factors for each record using population growth. See the [capital gains projection guide](https://github.com/PolicyEngine/policyengine-uk/blob/main/docs/capital-gains-projection.md).

We apply this to: `capital_gains`, `capital_gains_badr`, `capital_gains_before_response`, `capital_gains_carried_interest`, `capital_gains_investors_relief`, `capital_gains_residential_property`

## Savings income

When we project a dataset to later years (up to 2032-33), we grow savings income by the path the dataset says its savings income was calibrated to. A dataset that declares the `obr_savings_income_2022_2025` projection grows it by the OBR's savings income forecast per person from 2022-23 to 2025-26 and by per capita GDP in other years. A dataset that declares nothing grows it by per capita GDP in every year, as before. The OBR's series is the "Savings income" row of its receipts table "Self-employed income streams: growth rates" (October 2026 EFO, Table 4.5, from 2024-25; earlier years from the March 2026 and October 2024 EFOs), divided by population growth.

| Fiscal year | 2022 | 2023 | 2024 | 2025 |
|-------------|------|------|------|------|
| OBR savings income | 50.4% | 129.9% | 35.0% | 0.6% |
| Per person | 48.8% | 126.8% | 33.7% | 0.3% |

From 2023-24 to 2025-26 the OBR's savings income rises 35.8%, where per capita GDP and population growth would give 10.2%. After 2025-26 these variables follow per capita GDP under either rule.

The declaration matters because a dataset's savings income is fitted to targets its builder moved forward along some path. Growing it by a different path would miss those targets. Datasets store the declaration in the H5 root attribute `policyengine_uk.savings_income_projection`.

We apply this to `non_cash_isa_cash_interest`, `other_investment_income` and `savings_interest_income`, and to ISA interest in datasets whose ISA income contract projects it additively. Datasets with the legacy gross contract grow gross interest, ISA interest included, and hold the ISA part flat. Inputs given directly to a calculation, and years after the dataset projection, use the index each variable declares: household interest income (ONS D.41) for interest and per capita GDP for other investment income.

## Council tax

The table shows the inputs to council tax uprating. We use the OBR's October 2026 receipts figures (Expenditure Table 5.1) from 2025-26 for England and Wales and from 2027-28 for Scotland. The 2023 and 2024 inputs use MHCLG's council tax requirement for England, the Scottish Government's net amount billed and the Welsh Government's net collectable debit. For Scotland in 2025-26 and 2026-27, the inputs combine published average Band D bill growth with household weight growth.

| Fiscal year | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|
| England | 6.6% | 6.5% | 7.0% | 6.1% | 5.2% | 5.6% | 5.5% | 5.4% | 5.3% |
| Scotland | 6.4% | 2.4% | 9.2% | 7.4% | 3.9% | 3.9% | 3.9% | 3.9% | 3.9% |
| Wales | 7.1% | 9.9% | 7.7% | 7.4% | 7.4% | 7.4% | 7.4% | 7.4% | 7.4% |

Household weights grow with population. Dividing each country's growth factor by household weight growth gives the national factor for individual bills. Where the inputs follow receipts, applying this factor makes the weighted total grow with receipts. Scotland's national fallback increases bills by 8.83% in 2025-26 and 7.14% in 2026-27. Northern Ireland has domestic rates, so the model holds any stored `council_tax` there flat.

For Scottish homes, the model multiplies the stored bill by the current council's Band D charge divided by the previous year's charge in the previous council. Where a move changes the band or crosses the border, it also applies the statutory proportions of both bands, and so it does where a disabled band reduction starts or ends. A freeze holds the whole bill. A cap limits its increase. Without an earlier council column the model takes a Scottish home to have been in the same council. Scotland has published charges in the model from 2022-23 through 2026-27. National growth applies if a council is unknown (Maidstone counts as unknown without an English region) or either charge is unpublished. A positive charge that a reform names counts as published in its own years, also when it is changed on a simulation that is already built. Where the charge of the year before isn't known, as before 2022-23, the bill keeps national growth instead, in the year after too unless it came within 1% of the named charge anyway, or within 15% beside a freeze or cap. A freeze or cap lowers the later bills of a home that stays in its council. A charge that a reform names, the charge after it and the charge of a new council are due in full once the limit has ended. A bill moves to it from the forecast charge of the year before, and returns to the forecast charge of the year after. A home that moves between known councils in a year without published charges goes to the new council's forecast charge, before any cap. A cap then limits the home's own bill.

Under sections 74 and 78 of the Local Government Finance Act 1992, the charge and band proportion apply to the year in question. For known councils the model removes an expired band reform even on a national growth step. If a reform sets either the charge or the proportion to zero, the projection keeps the last positive bill and each person's share reported as `council_tax_benefit_reported`. It resumes from that basis when the reform ends, using intervening local changes and national growth for unpublished steps. For example, after a zero charge in 2026-27, national growth for 2027-28 applies to the bill based on the original 2026-27 charge. An observed zero stays zero. To reproduce later years, project from the original observation, including the years before the zero.

For a Scottish freeze, set `gov.contrib.scotland.council_tax_growth_limit.in_effect` to true for the fiscal year. To cap the rise, also set `maximum_bill_growth` under that parameter group to the maximum nominal rate after adjusting for household weight growth. These settings apply to stored bills, reported reductions and projected Band D amounts.

The simulated bill uses the authority's published Band D charge for the year. Before 2022-23 in Scotland and before 2025-26 in England and Wales, the model retains the 2025-26 charge as a proxy. Inverclyde's 2024-25 charge of £1,547.01 is the amount set before its resident rebate. A stored bill net of that rebate (£1,429.77 in band D) grows by too little: £1,433.73 instead of £1,551.30 in 2025-26. After the last published year, the model compounds the annual bill factors for the authority's nation. A new publication, even at the same price, becomes the base for later years.

The parameter tree projects charges before the formula reads them. A reform can replace a council's charge with a fixed amount, including its last published price. When the change expires, the projected charge includes growth during the freeze. For example, setting Maidstone to £2,502.59 for 2027-28 alone leaves its 2028-29 charge at £2,773.15.

Pass changes to receipts growth, household weight growth or Scottish caps as dated changes when constructing the simulation. A fall of 100% in receipts or a Scottish cap of −100% makes the projected charge zero for that year and later years. Editing a growth rate after projection leaves the calculated charges in place. Only a stored Scottish bill that moves to a forecast charge then uses the edited rate.

For a council's charge, `2028` selects 2028-29 both at construction and through `Scenario.from_reform(...).apply(sim)` on an existing simulation. The explicit period `year:2028:1` selects the same year. For a dated change on an existing simulation, cover the 1 January label of each intended year.

The OBR also forecasts council tax levels in Table 5.1. Our estimate can grow faster when household weights grow more slowly than the OBR’s forecast tax base. The last explicit receipts forecast is for 2031-32. Later years use the growth rates returned by the parameters. From 2033-34 the model carries stored bills forward unchanged. Simulated charges grow through the economic indices' horizon, currently 2074-75, and then stay at the final indexed amount.

The model rounds projected Band D to the nearest penny once, then applies the band ratio and rounds again, with half pennies rounded up. A supplied Band D charge bypasses projection. The simulated bill is separate from `council_tax`, the input used for Council Tax Reduction and household budgets.

For a gross estimate of Scotland's proposed Bands I and J from 2028-29, enable `gov.contrib.scotland.high_value_council_tax.in_effect`. The model subtracts the old gross band charge from the proposed gross charge for owner-occupied main residences using the local Band D amount and a house-price index proxy for April 2026 valuations. Transitional protection, exemptions, discounts and Council Tax Reduction are outside this gross estimate. Population estimates require data covering Scottish homes above the thresholds. [Scottish Parliament bill](https://www.parliament.scot/bills-and-laws/bills/s7/council-tax-high-value-dwellings-etc-scotland-bill).

## Domestic rates

A Northern Ireland household's rates bill equals its home's capital value times the sum of the regional rate and its council's district rate. Domestic capital values stay at the 1 January 2005 valuation list, so the bill grows with those two rates. We grow `domestic_rates` by their combined growth across the 11 councils, weighted by the domestic rates households paid to each council the year before. From 2027-28 we hold the 2026-27 growth, assuming the domestic regional rate rises 5% a year, as the Finance Minister's draft Budget proposed to 2028-29, and district rates keep their 2026-27 growth. Households outside Northern Ireland have no domestic rates.

| Fiscal year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 1.3% | 6.3% | 4.9% | 4.7% | 4.3% | 4.3% | 4.3% | 4.3% | 4.3% | 4.3% |

## Water and sewerage

We project `water_and_sewerage_charges` by country. Households in England and Wales follow the average household bill from Ofwat. Households in Scotland follow Scottish Water's charges, which Scottish Water sets within limits from the Water Industry Commission for Scotland. The England and Wales series ends at 2029-30 and keeps that rate in later years. The Scottish series runs to 2032-33. Northern Ireland has no domestic water charges, so any a dataset gives its households stay flat. These country routes run to the end of the dataset projection in 2032. From 2033 policyengine-core grows every household's charges by the Ofwat index the variable declares, in Scotland and Northern Ireland too. That index grows to 2074, the last year any growth series covers, so charges hold from 2075.

| Fiscal year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 | 2032 |
|-------------------|------|------|------|------|------|------|------|------|------|------|------|
| England and Wales | 5.2% | 9.2% | 4.4% | 27.0% | 5.4% | 6.2% | 6.2% | 5.0% | 5.0% | 5.0% | 5.0% |
| Scotland | 4.2% | 5.0% | 8.8% | 9.9% | 8.7% | 5.7% | 4.6% | 4.4% | 4.5% | 4.5% | 4.5% |

## House prices

We use the OBR's house price growth (October 2026 EFO, economy Table 1.16).

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 9.3% | 0.4% | 0.7% | 2.6% | 2.1% | 2.4% | 2.8% | 2.8% | 2.8% | 2.8% |

We apply this to: `additional_home_value`, `additional_residential_property_purchased`, `buy_to_let_property_value`, `main_residence_land_value`, `main_residence_value`, `other_residential_property_value`

## Mortgage interest

We use the OBR's mortgage interest rate index growth rates. The OBR's October 2026 EFO stops forecasting mortgage interest payments after 2029, so for 2030 we use its November 2025 forecast, and we hold that rate in later years.

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 14.6% | 52.2% | 27.3% | 9.5% | 6.2% | 11.6% | 6.7% | 4.8% | 5.5% | 5.5% |

We apply this to: `mortgage_interest_repayment`, `property_finance_costs`, `property_finance_costs_brought_forward`

## Private pension index

We use RPI year-on-year change from the previous year, capped at 5%.

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 5.0% | 5.0% | 5.0% | 3.6% | 4.1% | 3.6% | 4.3% | 3.0% | 3.0% | 2.3% |

We apply this to: `private_pension_income`

## Rent

We project `rent` by tenure. Each household that rents privately follows the ONS Price Index of Private Rents for its region to 2025 and then the OBR's UK private rents forecast (October 2026 EFO, economy Table 1.7). With no published regional forecast, every region takes the UK rate from 2026, and a household with no recorded region takes the UK rate in every year.

Every other household follows social rent growth. To 2025 we use the Regulator of Social Housing's stock-average general needs rent growth in England. The OBR publishes no social rent forecast, so from 2026 we apply the England social rent cap: CPI inflation in the previous September plus 1 percentage point.

Both series run to the end of the dataset projection in 2032, and we apply each series' 2031 rate again in 2032. From 2033 each household's `rent` holds at its 2032 value, because the variable declares no uprating index.

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-----------------|------|------|------|------|------|------|------|------|------|------|
| Private rent, UK | 4.3% | 7.4% | 8.7% | 6.3% | 3.4% | 2.6% | 2.0% | 2.1% | 2.4% | 2.6% |
| Social rent | 1.6% | 4.1% | 7.2% | 8.0% | 4.8% | 4.5% | 4.4% | 3.0% | 3.2% | 3.0% |

## Per capita mixed income

We derive these rates as calendar-year mixed income growth from the OBR's October 2026 EFO (Table 1.12) divided by population growth, in the same way.

| Year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 2.8% | -0.6% | 2.8% | 0.5% | 3.0% | 3.2% | 3.5% | 3.8% | 4.0% | 4.0% |

We apply this to: `owned_company_income_share`, `self_employment_gross_receipts`, `self_employment_income`, `trading_loss`

## Gambling duty bases

We grow each gambling duty's base per person with its own series, and get each year's base by dividing the duty's receipts by the rate the model charges that year. We take receipts from HMRC's outturn for 2025-26 and from the OBR's October 2026 EFO (receipts Table 4.10) from 2026-27, and divide the base's growth by population growth: (1 + base growth) / (1 + population growth) − 1. Growing the base rather than receipts lets the model apply its own rate changes once. See the [gambling duties guide](https://github.com/PolicyEngine/policyengine-uk/blob/main/docs/engineering/gambling-duties.md#projection).

| Fiscal year | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|
| General Betting Duty | -4.4% | -4.4% | 2.6% | 4.3% | 3.2% | 2.7% | 2.6% |
| Pool Betting Duty | -51.3% | -28.9% | -5.4% | 6.5% | -1.0% | 5.3% | 4.1% |
| Remote Gaming Duty | 13.3% | 9.2% | 0.9% | 2.0% | 2.0% | 1.1% | 0.4% |
| Machine Games Duty | 4.9% | 5.4% | -0.4% | 3.5% | 0.8% | 0.9% | 2.1% |
| Gaming Duty | 4.8% | 0.0% | 6.0% | 0.0% | -0.1% | 0.3% | -0.7% |
| Bingo Duty | 3.0% | -0.2% | -0.1% | -0.2% | -0.2% | -0.2% | -0.2% |
| Lottery Duty | 4.8% | -15.4% | 2.2% | 2.9% | 3.0% | 2.6% | 2.7% |

We apply each series to its duty's bases:

- General Betting Duty: `betting_exchange_commission`, `financial_spread_betting_net_losses`, `horse_and_dog_pool_betting_net_losses`, `land_based_fixed_odds_betting_net_losses`, `other_spread_betting_net_losses`, `remote_other_betting_net_losses`, `remote_uk_horseracing_betting_net_losses`
- Pool Betting Duty: `pool_betting_net_receipts`
- Remote Gaming Duty: `remote_gaming_net_losses`
- Machine Games Duty: `machine_games_higher_rate_net_takings`, `machine_games_lower_rate_net_takings`, `machine_games_standard_rate_higher_stake_net_takings`, `machine_games_standard_rate_net_takings`
- Gaming Duty: `land_based_casino_net_losses`
- Bingo Duty: `bingo_net_receipts`
- Lottery Duty: `national_lottery_ticket_spending`

## Rail usage

We use passenger journeys in Great Britain from the Office of Rail and Road (Table 1220), and hold journeys flat from 2026-27, with no official forecast to follow. Household weights grow with population, so each household's `rail_usage` grows by journey growth divided by population growth: (1 + journey growth) / (1 + population growth) − 1. The weighted total then follows the journeys.

| Fiscal year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 38.4% | 14.9% | 6.2% | 5.5% | -0.2% | -0.1% | -0.2% | -0.2% | -0.2% | -0.2% |

## Population

We use the OBR's October 2026 population forecast to 2031-32, read from its economy tables (Table 1.1 real GDP over Table 1.5 real GDP per person, at Q2), and after that the population growth in the OBR's [long-term economic determinants for the March 2026 EFO](https://obr.uk/supplementary-forecast-information-release-long-term-economic-determinants-march-2026/), which follows the principal projection of the [ONS 2024-based national population projections](https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/populationprojections/bulletins/nationalpopulationprojections/2024based). On the March 2026 EFO the same reading of the tables reproduces the determinants' forecast years, so the October determinants, once published, should change only the later years.

| Fiscal year | 2022 | 2023 | 2024 | 2025 | 2026 | 2027 | 2028 | 2029 | 2030 | 2031 |
|-------------|------|------|------|------|------|------|------|------|------|------|
| Growth rate | 1.1% | 1.3% | 1.0% | 0.3% | 0.2% | 0.1% | 0.2% | 0.2% | 0.2% | 0.2% |

We apply this to: `household_weight`
