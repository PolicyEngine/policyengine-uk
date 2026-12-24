# Comparing carbon-tax methods with LSE's 2020 study

This page compares the methods in the [LSE report *Distributional impacts of a
carbon tax in the UK: Report 2*](https://www.lse.ac.uk/GranthamInstitute/wp-content/uploads/2020/03/Distributional-impacts-of-a-UK-carbon-tax_Report-2_analysis-by-income-decile.pdf)
(March 2020) with PolicyEngine UK's carbon-tax formulation. It does not present
a new PolicyEngine incidence estimate or a numerical validation of the report.

## The LSE comparison

The report compares household bills in 2030 under existing carbon pricing
(scenario 1) with a carbon tax starting at £50 per tonne of CO2 in 2020 and
rising to £75 in 2030 (scenario 2). Scenario 2 has no revenue recycling.
These are the report's hypothetical scenarios, rather than a description of
current policy. See [printed page 13 (PDF page 16)](https://www.lse.ac.uk/GranthamInstitute/wp-content/uploads/2020/03/Distributional-impacts-of-a-UK-carbon-tax_Report-2_analysis-by-income-decile.pdf#page=16).

The report applies the tax to energy, transport and food unless otherwise stated.
It replaces road fuel duty and the EU Emissions Trading System charge on
domestic producers with the carbon tax, and specifies separate assumptions
for imported goods and rest-of-world pricing. Its income deciles are not
equivalised: household size and composition are not adjusted for in that
grouping. These assumptions appear on printed page 13.

The authors describe using the UK's multiregional input-output carbon-footprint
database and Living Costs and Food Survey expenditure profiles to allocate
household footprints across ten income groups.
See [printed page 16 (PDF page 19)](https://www.lse.ac.uk/GranthamInstitute/wp-content/uploads/2020/03/Distributional-impacts-of-a-UK-carbon-tax_Report-2_analysis-by-income-decile.pdf#page=19).
This does not establish a matching PolicyEngine dataset or survey vintage.

Figure 4.4 compares the two scenarios' average annual household carbon-tax bills
by income decile in 2030. It is a household-bill comparison, not a PolicyEngine
net-income result. See [printed page 20 (PDF page 23)](https://www.lse.ac.uk/GranthamInstitute/wp-content/uploads/2020/03/Distributional-impacts-of-a-UK-carbon-tax_Report-2_analysis-by-income-decile.pdf#page=23).
The bars have no exact value labels; this page does not transcribe their heights.

## What the PolicyEngine formulation represents

The [existing carbon-tax model explanation](https://github.com/PolicyEngine/policyengine-uk/blob/7a61e8c75872809d5f1a21bb1db7269a9ff814a1/docs/book/programs/contrib/ubi-center/carbon-tax.ipynb)
describes a hypothetical allocation of a consumption-related carbon burden.
The source links here are pinned to model commit
`7a61e8c75872809d5f1a21bb1db7269a9ff814a1`, rather than a new population run.

### Tax base and existing charges

PolicyEngine's [household footprint formula](https://github.com/PolicyEngine/policyengine-uk/blob/7a61e8c75872809d5f1a21bb1db7269a9ff814a1/policyengine_uk/variables/household/consumption/carbon.py)
adds category spending multiplied by carbon intensities. The model explanation
covers twelve consumption categories, rather than specifying the LSE report's
energy, transport and food tax-base assumptions.

The [carbon-tax formula](https://github.com/PolicyEngine/policyengine-uk/blob/7a61e8c75872809d5f1a21bb1db7269a9ff814a1/policyengine_uk/variables/contrib/ubi_center/carbon_tax.py)
allocates a burden from that footprint. That formula alone does not define the
LSE scenario's replacement of existing fuel-duty and emissions-trading charges.
A comparison would need an explicit baseline and reform that account for
those replacements; changing the carbon price alone does not specify them.

### Household bills and burden allocation

The same formula allocates a consumer share by each household's footprint.
It allocates the remaining corporate share using total emissions and the
household's shareholding exposure.
The [price and consumer-incidence fraction](https://github.com/PolicyEngine/policyengine-uk/blob/7a61e8c75872809d5f1a21bb1db7269a9ff814a1/policyengine_uk/parameters/gov/contrib/ubi_center/carbon_tax.yaml)
are separate parameters. This describes how the model allocates a burden,
not a measured distribution of household bills or a built-in LSE price path.

### Income groups and data

The LSE result uses the non-equivalised income groups described above.
The existing PolicyEngine model explanation provides no corresponding
decile-incidence estimate. Its chart shows fixed 2019 fallback carbon
intensities, not the distributional effect of a tax.

The footprint and allocation formulas also do not certify the spending
imputations, survey vintage, weights or calibration of a dataset used for a
particular run. Those facts must come from that run's data provenance.

## The numerical comparison remains open

An aligned comparison still needs an actual PolicyEngine baseline, reform and
result receipt. It must identify the year and price basis, sector and existing-tax
treatment, recycling assumptions, income grouping, weights and result metric,
together with the model, runtime and data versions used.

Until those are available, the differences above describe methods that need
to be reconciled; they do not explain an observed numerical discrepancy.
The PolicyEngine incidence estimate and quantitative comparison requested in
[issue 443](https://github.com/PolicyEngine/policyengine-uk/issues/443)
remain open.
