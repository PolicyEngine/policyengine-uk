# Minimum Income Standard research budgets

The Centre for Research in Social Policy at Loughborough University produces
the Minimum Income Standard (MIS) with support from the Joseph Rowntree
Foundation (JRF). The research prices the goods and services that groups of
members of the public agree households need for an acceptable living standard.
[The 2026 report](https://www.jrf.org.uk/income-savings-and-debt/a-minimum-income-standard-for-the-united-kingdom-in-2026)
publishes weekly budgets at April 2026 prices.

PolicyEngine exposes the report's four illustrative household cases as
explicitly selected research benchmarks. These budgets do not change tax or
benefit awards, household income, government accounts or the model's poverty
measures. JRF distinguishes MIS from the official relative-income poverty line.

## Select a published research case

Set the household's annual `minimum_income_standard_research_case` input to
one of these values:

- `SINGLE_WORKING_AGE`: one working-age adult.
- `PENSIONER_COUPLE`: a pensioner couple.
- `LONE_PARENT_TWO_CHILDREN`: a lone parent with one child aged 2–4 and one of
  primary school age.
- `COUPLE_TWO_CHILDREN`: a couple with those same two children.

The default, `UNKNOWN`, leaves the benchmark unselected. Both monetary outputs
then return zero as a marker for no selection.
`minimum_income_standard_research_case_is_selected` identifies an explicit
choice. It does not confirm that the household matches the research example.

The model does not infer a case from ages, relationships, school status,
geography or other household facts. The general UK standard concerns urban
areas outside London. The four examples do not cover mixed or multi-family
households or additional disability and location-related needs. Use a source
that covers those circumstances before extending the benchmark to them.
[Loughborough's household budget guidance](https://www.lboro.ac.uk/research/crsp/minimum-income-standard/household-budgets/)
describes the wider research.

## Choose the income basis

`minimum_income_standard_ahc` uses Table 3's budget excluding rent, childcare,
council tax and water, which JRF describes as comparable to after-housing-cost
income. `minimum_income_standard_bhc` uses its budget excluding childcare and
council tax, described as comparable to before-housing-cost income. Neither
quantity is a gross earnings requirement.

The BHC-comparable budget includes Table 3's indicative rent. JRF bases that
rent on lower-quartile private rents for the relevant property sizes in the East
Midlands.

Both outputs multiply the published weekly amount, rounded to the penny, by
52. They express an annualised research budget in pounds for the selected
example. They do not divide by an equivalisation factor.

| Research case | Weekly AHC-comparable budget | Annualised AHC-comparable budget | Weekly BHC-comparable budget | Annualised BHC-comparable budget |
| --- | ---: | ---: | ---: | ---: |
| `SINGLE_WORKING_AGE` | £310.25 | £16,133.00 | £459.76 | £23,907.52 |
| `PENSIONER_COUPLE` | £405.65 | £21,093.80 | £581.59 | £30,242.68 |
| `LONE_PARENT_TWO_CHILDREN` | £634.94 | £33,016.88 | £838.62 | £43,608.24 |
| `COUPLE_TWO_CHILDREN` | £804.38 | £41,827.76 | £1,008.06 | £52,419.12 |

Source: [JRF 2026 report, Table 3](https://www.jrf.org.uk/income-savings-and-debt/a-minimum-income-standard-for-the-united-kingdom-in-2026#section-33666-title).
The accompanying workbook records the AHC-comparable budgets in `Table 3!B27:E27`
and the BHC-comparable budgets in `Table 3!B28:E28`.

For example, explicitly selecting `SINGLE_WORKING_AGE` for model year 2026
returns an AHC-comparable budget of £310.25 × 52 = £16,133 and a BHC-comparable
budget of £459.76 × 52 = £23,907.52. The selected example does not alter the
household's calculated income.

## Research year and coverage

The implemented snapshot supports model year 2026, the UK 2026–27 modelling
year, at April 2026 prices. Requesting either monetary benchmark for a selected
case in another year raises `ValueError`. Leaving the selector `UNKNOWN`
continues to return zero and a false selection flag in every year.

A case selected for 2026 stays selected in later years, because the model
carries household inputs forward. Requesting either budget for a later year
then raises the error for the whole simulation, even if only one household has
a case selected. For a run that covers several years, set the selector to
`UNKNOWN` for each year after 2026, or request these budgets for 2026 only.

The model does not extrapolate the snapshot to earlier or later years, estimate
MIS for other household types, calculate a below-MIS poverty flag or estimate
the population below MIS. [Issue 130](https://github.com/PolicyEngine/policyengine-uk/issues/130)
tracks the broader integration.
