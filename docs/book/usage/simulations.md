# Running simulations

The `Simulation` class is the heart of PolicyEngine UK - it calculates tax and benefit outcomes for people and households. This guide walks you through everything from basic calculations to advanced microsimulation analysis.

## Creating your first simulation

Every simulation starts with a situation that describes the people, benefit units, and households you want to analyse:

```python
from policyengine_uk import Simulation

situation = {
    "people": {"person_1": {"age": {2025: 30}, "employment_income": {2025: 30_000}}},
    "benunits": {"benunit_1": {"members": ["person_1"]}},
    "households": {"household_1": {"members": ["person_1"]}},
}

sim = Simulation(situation=situation)
income_tax = sim.calculate("income_tax", 2025)
print(f"Income tax: £{income_tax[0]:.2f}")
```

This creates a simulation for one person and calculates their annual income tax liability. The result shows they would pay £3,486 per year in income tax.

```{tip}
All calculations in PolicyEngine UK return arrays, even for single-person simulations. Use `[0]` to get the first (and only) result, or `.mean()` for the average across all entities.
```

## Understanding the situation structure

The situation dictionary has three main sections:

**People** define individuals with their characteristics:
```python
"people": {
    "sarah": {
        "age": {2025: 28},
        "employment_income": {2025: 35_000},
        "pension_contributions": {2025: 2_800}
    },
    "tom": {
        "age": {2025: 32},
        "self_employment_income": {2025: 18_000}
    }
}
```

**Benefit units** group people for benefit calculations (typically families):
```python
"benunits": {
    "family": {
        "members": ["sarah", "tom"]
    }
}
```

Give two single adults a benefit unit each in the same household. Setting
`relation_type` to `SINGLE` or `is_couple` to `false` does not split a claim
or undo an inferred partner. If a situation says a unit is single and the
model still finds a claimant and partner, it warns once and leaves the
amounts unchanged. An explicit couple entry takes precedence.
`is_married: false` alone can describe an unmarried couple.
Supplying `is_claimant_or_partner` for everyone settles the roles without a
warning. It does not create a second claim.

**Households** group people who live together:
```python
"households": {
    "home": {
        "members": ["sarah", "tom"],
        "rent": {2025: 11400},  # Annual rent
        "council_tax": {2025: 1_800}   # Annual
    }
}
```

## Calculating different variables

PolicyEngine UK can calculate hundreds of variables. Here are some common ones:

```python
# Taxes
income_tax = sim.calculate("income_tax", 2025)
national_insurance = sim.calculate("national_insurance", 2025)
council_tax = sim.calculate("council_tax", 2025)

# Benefits
universal_credit = sim.calculate("universal_credit", 2025)
child_benefit = sim.calculate("child_benefit", 2025)
state_pension = sim.calculate("state_pension", 2025)

# Summary measures
net_income = sim.calculate("household_net_income", 2025)
in_poverty = sim.calculate("in_poverty", 2025)
marginal_tax_rate = sim.calculate("marginal_tax_rate", 2025)
```

```{note}
These calculations return arrays because simulations can handle multiple people, benefit units or households simultaneously. Each variable gives you results at the appropriate level - income tax is calculated per person, Universal Credit per benefit unit, and council tax per household.
```

## Main-home land inputs

`main_residence_land_value` supplies the land component of a household's
`main_residence_value`, as an annual stock in GBP. Pair it with the annual
household Boolean `main_residence_land_value_supplied`. When the flag is
`True`, the amount replaces the main home's regional estimate in
`household_land_value`, including when the amount is zero. When the flag is
`False` or absent, the regional estimate applies regardless of the amount.
The amount defaults to zero and the flag defaults to `False`; the model never
infers coverage from a positive value. Households in one simulation can use
different paths. The fallback uses `region`, not the default or a supplied
`local_authority`.

For example, a London household with a £100,000 main home and no other property
has £85,000 of estimated land under the existing regional intensity. Supplying
£25,000 of main-home land with the flag set to `True` changes
`household_land_value` to £25,000 and leaves `property_wealth` at £100,000.
The land already belongs to that property's value and adds nothing to
`total_wealth` or means-tested capital.

Both situation carry-forward and dataset projection grow the amount by the
same annual OBR house-price index as `main_residence_value`. This holds the
supplied land share fixed; it does not recalculate land as a residual when
house prices and rebuild costs grow at different rates. The Boolean coverage
flag carries forward without uprating. Explicit inputs for later years replace
the carried amount or flag for those years.

## Apprenticeship inputs

Apprentice status and entitlement to the apprentice minimum wage use separate
annual person inputs:

- `is_apprentice` records apprentice status and continues to determine the
  apprentice employer National Insurance relief, subject to its age limit.
- `is_in_first_year_of_apprenticeship` records whether the person is within
  the first 12 months of the current apprenticeship employment. It defaults
  to `False`; it does not establish apprentice status on its own.

The apprentice minimum wage applies when `is_apprentice` is true and the
person is either under 19 or has the first-year input set to true. Both
`minimum_wage` and `minimum_wage_category` use this rule. At age 19 or over,
an apprentice with a false or omitted first-year input uses the ordinary
age-related rate. A later-year apprentice under 25 can therefore retain
employer National Insurance relief while using the ordinary minimum wage.

The first 12 months refer to the current apprenticeship employment, rather
than an academic or training-provider year. Employment with a previous
employer counts where statutory continuity is preserved. A genuinely
separate apprenticeship contract starts a new period, as explained in
[HMRC's apprenticeship contract guidance](https://www.gov.uk/hmrc-internal-manuals/national-minimum-wage-manual/nmwm05300)
and [regulation 5](https://www.legislation.gov.uk/uksi/2015/621/regulation/5).

For example, the person inputs for a 22-year-old in the first 12 months are:

```python
"parent": {
    "age": {2026: 22},
    "is_apprentice": {2026: True},
    "is_in_first_year_of_apprenticeship": {2026: True},
    "employment_income": {2026: 8_000},
}
```

Previously, setting only `is_apprentice` selected the apprentice minimum
wage at every age. Existing callers must now supply the first-year input
for apprentices aged 19 or over who qualify for that rate. Missing tenure
does not establish that someone has completed 12 months; the false default
avoids assuming eligibility for the lower rate. The distinction also affects
the minimum-income conditions for Tax-Free Childcare, extended childcare
entitlement and the Childcare Offer for Wales.

These inputs classify the model's annual period. The model does not infer
an apprenticeship start date, change the classification at a birthday or
anniversary within the year, or advance apprenticeship tenure during dataset
projection. Callers must supply the classification for each modelled year.
Annual minimum-wage calculations retain the existing fiscal-year conversion:
the model uses the rate in force on 30 April for the whole labelled year.
This change does not introduce a pay-reference-period calculation or alter
the dated rate parameters.

## Plan 2 student loan interest during the course

Until the end of the tax year in which a borrower completes or leaves the
course, a Plan 2 loan bears interest at RPI plus 3 points at any income, subject
to any cap in force
([regulation 21A(2)(a)](https://www.legislation.gov.uk/uksi/2009/470/regulation/21A)).
After that, interest depends on income from 6 April 2016. Before that date it was
RPI alone. The model can't tell which borrowers are in the first period. Set
`in_plan_2_course_period` to true for the person:

```python
"graduate": {
    "age": {2025: 22},
    "student_loan_plan": {2025: "PLAN_2"},
    "in_plan_2_course_period": {2025: True},
    "employment_income": {2025: 25_000},
}
```

Their `student_loan_interest_rate` for 2025-26 is then 6.66%. Answer yes
(`True`) during the course period and no (`False`) afterwards. Here a no gives
3.66%. From April 2016, answer no for a part-time course after the tax year
containing the fourth anniversary of its start, even if the course continues.

Give a separate answer for each person and tax year. Leave it out if unknown.
Without an answer the model keeps its previous income-based estimate, even
when another borrower answers. This can differ from an explicit no because
the estimate uses the old September thresholds and tapers even in 2015-16.
In input arrays use 1 for yes, 0 for no and -1 for unknown. A yes/no column
answers for everybody in it, so a person without a yes counts as a no.

Also leave it out for any tax year in which another rule sets the rate. That is
so, for example, if the borrower pays off the loan, repays by direct debit under
regulation 18, defers the loan for teacher training under regulation 16(3) or
lives abroad, or if the Student Loans Company charges the higher rate because it
lacks their details (regulations 21A and 21AA).

To reform both income calculations, set `upper_threshold` and
`post_course_upper_threshold` together, and likewise `additional_rate` and
`post_course_additional_rate`. The course period uses `course_period_additional_rate`.

## Foster parents between placements

Housing Benefit and Universal Credit use separate annual person inputs:

| Input | Assessed period without a placement |
| --- | --- |
| `is_housing_benefit_approved_foster_parent_without_placement` | No more than 52 consecutive weeks since the last placement ended, or since first approval if there has never been a placement. |
| `is_approved_foster_parent_without_placement` | No more than 12 calendar months on the same basis, for Universal Credit. |

Set the relevant fact for an approved foster parent or carer with no current
placement. For example, a placement ending on 1 May 2019 is 365 days in the
past on 30 April 2020: supply `False` for the Housing Benefit input and
`True` for the Universal Credit input. Exactly 52 weeks (364 days) still
satisfies the Housing Benefit condition. These limits also apply to a newly
approved carer awaiting their first placement.

### Migration

The Universal Credit input defaults to `False`. For compatibility with
existing callers, the calculated Housing Benefit default uses that input
when no Housing Benefit input array is stored for the annual period. A
calculated default containing a `True` value emits a `UserWarning` asking
the caller to provide the Housing Benefit assessment. An all-false legacy
default emits no migration notice.

This fallback preserves legacy behaviour but assumes the shorter Housing
Benefit condition is met. The Universal Credit fact does not establish that
52 weeks have not elapsed. Supply
`is_housing_benefit_approved_foster_parent_without_placement` explicitly
when the Housing Benefit assessment is known: `False` overrides a true
Universal Credit fact, and `True` can establish the Housing Benefit
condition without changing the Universal Credit fact. Explicit Housing
Benefit inputs do not use the fallback or emit its migration notice.

Core stores an input as a population array for a period. A stored Housing
Benefit array takes precedence over the calculated default for that array.
A situation that gives an input to one household leaves the others' values
calculated, but anyone left out in the same household takes the variable's
default. An array set with `set_input`, or in a dataset, covers everyone.
Core stores rows with different input periods separately, so one household can
give a year where another gives a month. The model records which rows supplied
each stored period, including explicit zeros and rows varied by an axis.
`Simulation.dataset` keeps note of who gave nothing, but a copy of it or a saved
file does not. Its unentered values then count as entered defaults. The frame
`to_input_dataframe` returns holds the values worked out for them, so a later
reform does not change those. A simulation that loads the frame also takes them
as entered, and carries them into later years. If you export several years, give
such an input to every household, or to none.
Supply the Housing Benefit fact for every relevant person in the household. Do
not rely on partially specified person rows to inherit the Universal Credit
fact individually.

These inputs classify the annual scenario supplied by the caller. The model
does not calculate the gap from placement or approval dates, change status
within a year, or prorate an award at either limit. Supply assessed facts for
each modelled year; this change adds no survey-data imputation.

Housing Benefit's qualifying-parent definition also requires a spare bedroom.
Its existing calculation assumes one is available because it does not observe
that condition. The new input does not resolve that separate limitation or
change the current-placement route.

See the [Housing Benefit rules](https://www.legislation.gov.uk/uksi/2006/213/regulation/2),
[Northern Ireland equivalent](https://www.legislation.gov.uk/nisr/2006/405/regulation/2),
[official first-approval guidance](https://www.gov.uk/housing-benefit/what-youll-get)
and [Universal Credit rule](https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12).

## Spare bedrooms in social housing

For a council or housing association tenancy, enter the whole dwelling's
`num_bedrooms` on the household. Zero means unknown and prevents a size reduction.
One extra bedroom reduces the eligible social rent by 14%. Two or more
reduce it by 25%. Gross rent stays on the household. Both benefits subtract
non-dependant contributions after this calculation.

Universal Credit uses `LHA_allowed_bedrooms`. Neither benefit applies the
private four-bedroom limit. [Housing Benefit](https://www.legislation.gov.uk/uksi/2006/213/regulation/B13)
counts everyone living in the dwelling, including adult joint tenants in
the same family. For each claim, it leaves out children and young people
[placed with that claimant or partner](https://www.legislation.gov.uk/uksi/2006/213/regulation/21)
for adoption or fostering. Other joint tenants count those children.
Housing Benefit applies the percentage before dividing the rent. From
4 December 2013 to March 2017, each adult tenant who needed overnight care
qualified for an extra bedroom, including a joint tenant in the same benefit
unit. A couple who both qualified shared one extra room. From April 2017,
allow at most one overnight care room for the claimant’s group and one for
the other joint tenants and their partners.
[Universal Credit](https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35)
divides the unreduced rent when a person outside the listed family is liable.
Where families enter separate `personal_rent` or `benunit_rent` amounts
without joint liability, neither benefit makes a cut because the number of
rooms each family rents is unknown.

Supply `is_shared_ownership_tenancy` or `meets_sanctuary_scheme_exemption`
on the benefit unit where applicable. Housing Benefit also exempts a claim
if either partner has reached Pension Credit age. Only Housing Benefit
exempts a council mobile home pitch or houseboat mooring. The model treats
mobile accommodation as site or mooring charges. It uses the combined
`in_specified_or_temporary_accommodation` flag as a proxy for exempt housing.
Universal Credit excludes those accommodation costs altogether.
It cannot distinguish all supported accommodation arrangements.

For the Housing Benefit cap, also set `in_specified_accommodation` on the
benefit unit if the dwelling qualifies under regulation 75H in Great Britain
or 73H in Northern Ireland. With both flags true, the calculated Housing
Benefit cap total counts Housing Benefit as zero. Leave the second flag
false for ordinary temporary accommodation. The second flag alone has no
effect. Both flags carry into later years, so enter false for the year the
family moves out. Universal Credit already excludes Housing Benefit from its
own cap.

For [Housing Benefit rent protection](https://www.legislation.gov.uk/uksi/2006/213/regulation/12BA),
enter the family's annualised `housing_benefit_protected_social_rent` while
protection applies, even if no bedroom is spare or the count is unknown. This can preserve a higher
rent after a linked person's death for up to 12 months or at the start of a
claim for up to 13 weeks.
The amount counts only for the year you enter it for, and for the whole of
that year. The model does not infer the protected period.

The rent stays unreduced where the model leaves out another part of the
award, or may do, because the reduction would usually take that award further from the
law. In Housing Benefit this applies to working-age families with income above
the applicable amount, in these cases:

- The family has a child. The applicable amount leaves out the children's
  amounts.
- The claimant or partner has ESA in either group, or
  `housing_benefit_claimant_has_limited_capability_for_work` is entered. The
  applicable amount leaves out the ESA components. Work-related awards from
  before 3 April 2017 still have one, and the model can't tell them from later
  awards. A family with the disability premium has no work-related component.
  From 2017-18 the reduction does apply where the weeks in the work-related
  group are entered (`esa_contrib_assessed_work_related_group_weeks`), because
  they stand for an award without the component. Report a protected award as an
  amount that holds its component instead. The rent still stays whole if the other partner has an award
  without such weeks, or has `uc_limited_capability_for_WRA`.
- A single claimant under 25 has ESA or limited capability for work. Enter
  `housing_benefit_has_main_phase_esa` for the full allowance.
- An award such as PIP or DLA, or blindness, is entered without
  `is_disabled_for_benefits`.
- A carer has pay, or either partner has pay beside ESA. Enter
  `housing_benefit_special_earnings_disregard_eligible` for the £20 a week
  disregard.
- Someone with ESA, Severe Disablement Allowance, Incapacity Benefit or credits
  for limited capability for work has pay of their own. Enter
  `housing_benefit_permitted_work_disregard`.
- `housing_benefit_applicable_amount` is entered for another family in the
  simulation only. Enter it for every family.

In Universal Credit it applies in these cases:

- A child has DLA or PIP but no disabled child addition. Enter
  `is_disabled_for_benefits` for the child.
- A claimant has ESA with the support component. Enter
  `uc_limited_capability_for_WRA`.
- A claimant has work-related ESA. An award from before 3 April 2017 still
  brings an element, which the model leaves out from 2017-18, and it can't tell
  such an award from a later one. If the ESA began later, enter
  `uc_limited_capability_for_work`.

Each entry that a point tells you to make gives the missing amount, and the
reduction then applies.
For children's amounts and ESA components, enter the family's full
`housing_benefit_applicable_amount`.

The model leaves Northern Ireland rent unreduced in every year. Housing
Benefit there had no reduction before 20 February 2017, and Universal Credit
none before 27 September 2017. Since then supplementary payments have made it
up: for [Housing Benefit](https://www.legislation.gov.uk/nisr/2017/35/made), under
[budget powers](https://www.legislation.gov.uk/nia/2022/22/notes/division/2)
after March 2020, and for
[Universal Credit](https://www.legislation.gov.uk/nisr/2025/58/made).
It does not check whether a positive award remains after the cut.
Annual scenarios use the rules on 30 April. In Scotland, Discretionary
Housing Payments make up the loss from the reduction. The model omits
these payments, so simulated losses can exceed what tenants lose in practice.

## Benefit cap grace periods

Enter only the part of a grace period that falls in each tax year, on the
benefit unit. The model spreads the award evenly and applies the cap only
outside that period. It cannot check past monthly earnings or work history.

For Universal Credit, enter `uc_benefit_cap_grace_period_months`. Count
assessment periods in which the grace period starts or ends as well as those
wholly inside it. The nine months start on the most recent qualifying date
under [regulation 82](https://www.legislation.gov.uk/uksi/2013/376/regulation/82).

- For an existing claimant, use the first day of the assessment period in
  which earnings fall below the threshold.
- For a new claim, use the day after paid work ends, before entitlement begins.
  For example, if work ends on 31 March, count from 1 April.

Earnings must have reached the threshold in each of the preceding twelve
months. Use combined earnings for a couple.

For Housing Benefit, enter `housing_benefit_benefit_cap_grace_period_weeks`.
Under [regulation 75E](https://www.legislation.gov.uk/uksi/2006/213/regulation/75E),
count 39 weeks from the day after the last day of work. The claimant or
partner must have worked without entitlement to Income Support, Jobseeker’s
Allowance or Employment and Support Allowance in at least 50 of the 52 weeks
before that last day. Count overlapping weeks only once.

## Simulating policy scenarios

To test policy changes, create a scenario and apply it to your simulation. This example shows what happens when we increase Universal Credit's standard allowance for single people aged 25 or over from the current rate to £500 per month:

```{note}
Scenarios create reformed simulations without modifying your original baseline simulation. This allows easy comparison between policy options.
```

```python
from policyengine_uk import Scenario

# Create a scenario that increases UC standard allowance
scenario = Scenario(
    parameter_changes={
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": 500
    }
)

# A single person with low earnings
low_earner = {
    "people": {"person": {"age": {2025: 30}, "employment_income": {2025: 8_000}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}

# Simulate them with and without the scenario
baseline_sim = Simulation(situation=low_earner)
reformed_sim = Simulation(situation=low_earner, scenario=scenario)

# Compare the average UC payment between baseline and scenario
baseline_uc = baseline_sim.calculate("universal_credit", 2025).mean()
reformed_uc = reformed_sim.calculate("universal_credit", 2025).mean()

# Calculate the difference to see the policy impact
difference = reformed_uc - baseline_uc
print(f"Average UC increase: £{difference:.2f} per year")
```

## Working with families and children

Family situations require more detailed setup:

```{important}
Each person must belong to exactly one benefit unit and one household. Children should be included in the same benefit unit as their parents for accurate benefit calculations.
```

```python
family_with_children = {
    "people": {
        "parent": {"age": {2025: 35}, "employment_income": {2025: 28_000}},
        "partner": {"age": {2025: 33}, "employment_income": {2025: 12_000}},
        "child_1": {"age": {2025: 7}},
        # Annual childcare costs, recorded on the child
        "child_2": {"age": {2025: 4}, "childcare_expenses": {2025: 7200}},
    },
    "benunits": {"family": {"members": ["parent", "partner", "child_1", "child_2"]}},
    "households": {
        "home": {
            "members": ["parent", "partner", "child_1", "child_2"],
            "rent": {2025: 9600},  # Annual rent
        }
    },
}

family_sim = Simulation(situation=family_with_children)

# Calculate family-specific benefits - these are per benefit unit (family)
child_benefit = family_sim.calculate("child_benefit", 2025).mean()
childcare_support = family_sim.calculate("uc_childcare_element", 2025).mean()

print(f"Child benefit: £{child_benefit:.2f} per year")
# The element before the income taper, not the amount received
print(f"UC childcare element: £{childcare_support:.2f} per year")
```

## Using different data sources

### From pandas DataFrames

A DataFrame holds one row per person and one column per input and year, named
`variable_name__year` (note the double underscore `__`). This is the format
`Simulation.to_input_dataframe()` exports, so an exported frame loads back.

```python
import pandas as pd

from policyengine_uk import Simulation

df = pd.DataFrame(
    {
        "person_id__2025": [1, 2, 3, 4],
        "benunit_id__2025": [1, 1, 1, 2],
        "household_id__2025": [1, 1, 1, 2],
        "age__2025": [38, 36, 7, 70],
        "employment_income__2025": [32_000, 18_000, 0, 0],
        # A household value repeats on the row of each member.
        "region__2025": ["LONDON", "LONDON", "LONDON", "WALES"],
        "council_tax__2025": [1_800, 1_800, 1_800, 1_400],
    }
)

sim = Simulation(dataset=df)
print(sim.calculate("income_tax", 2025))  # One value per person
print(sim.calculate("council_tax", 2025))  # One value per household
```

By default, `to_input_dataframe()` exports supplied inputs. Pass
`include_computed_variables=True` to include stored calculated values as well.
For annual State Pension, this option calculates all three components before
exporting a partly calculated pension. Reloading these values treats them as
supplied overrides; use the default export to recalculate from the supplied data.

- `benunit_id__<year>` and `household_id__<year>` name each person's benefit
  unit and household. Without them, `person_benunit_id__<year>` and
  `person_household_id__<year>` name them; with neither, each person is a
  benefit unit and household of their own.
- A benefit unit or household variable takes the value on its members' rows,
  which must all hold the same value.
- Identifiers are whole numbers, and each person's `person_id` is their own.
- Without an explicit source year, the simulation's `dataset` is the
  `UKMultiYearDataset` the frame describes, with a year for each whole year
  the frame gives values for (identifier columns hold for every year, so
  they add none). With a declared source year, earlier inputs are retained
  directly on the simulation instead of becoming earlier dataset years.
  Values for a month or another period that is not one year are also set
  directly. A variable given for both months and the year is set column by
  column in the frame's order, since a year's value is spread over the
  months not already set.
- `to_input_dataframe()` gives the identifier columns for every year that one
  of its columns gives a whole year's value for, since a simulation built from
  the frame holds the identifiers in each of those years. So an exported frame
  loads back to a simulation that exports the same frame, even when the
  simulation was given inputs for years outside its data, such as the
  Universal Credit health element status the rebalancing records for 2026 to
  2029.
- Inputs carry forward to later years but not back to earlier ones. So when
  `set_input` gives a simulation an input for a year before every year it
  holds the identifiers for, it also gives the identifiers for that year.
  Formulas that read identifiers, such as the draws that place each person in
  their year of age, then read the same people and groups there as in the
  simulation its exported frame loads back to.

Frames exported from data-built simulations carry their source year in
`frame.attrs["policyengine_uk.data_year"]`. Reloading the frame keeps that year,
even when it also holds inputs for earlier years. Those earlier facts remain
supplied inputs; they do not move the source year used by calculations such as
the State Pension. Exports from situations do not invent a source-year
declaration.

pandas keeps the attribute when you select, drop or rename columns. If the
frame then gives whole-year inputs for later years but none for its declared
source year, as when an exported frame is cut to its later years, the loader
takes the first of those later years as the source year and emits a
`UserWarning` that names both years.

`no_economic_assumptions` holds a frame's later years at the source year's
amounts, as it does for a dataset. An input for a year before the source year
keeps its own amount and does not change the later ones.

A caller can explicitly declare a known source year on a frame. It must be an
integer from 1 through 9999; malformed declarations raise an error. Without
the attribute, the loader retains its existing inference from the earliest
whole-year data, then identifier years or the default input year if necessary.
After validating the frame, the loader emits a `UserWarning` when an unmarked
frame has recognized nonidentifier inputs for more than one whole calendar year.
The notice gives the earliest and latest years and the earliest year used for
inference. It does not change the supplied values or identify the intended source
year. Marked frames, frames with one annual data year, and frames with only
monthly, identifier or unknown-column years do not trigger this notice.

Preserve DataFrame attributes when serializing or transforming an exported
frame. CSV and other formats that discard `attrs` do not retain this declaration
or the existing ISA-income and savings-projection contracts automatically.
Restore those attributes before reloading when preserving the source's
declarations. The loader cannot recover metadata that a writer discarded.

```{important}
Older versions of the model stored `person_household_id` and
`person_benunit_id` as 32-bit floats, which round identifiers of `2**24`
(16,777,216) or more, so a frame they exported can hold large identifiers
rounded. The
loader takes the groups from the exact `household_id` and `benunit_id` columns,
preserving group membership when the frame is saved as CSV. It refuses a
frame that names its groups only with 32-bit float identifiers that large, and
warns when it names them only with wider floats that large, which may have
been rounded before they were saved.
```

### From entity tables with `UKSingleYearDataset` and `UKMultiYearDataset`

If your data is already split into person-, benefit-unit-, and household-level
tables, use the UK dataset classes directly:

```python
import pandas as pd

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

person_2025 = pd.DataFrame(
    {
        "person_id": [1, 2],
        "person_benunit_id": [1, 1],
        "person_household_id": [1, 1],
        "age": [35, 7],
        "employment_income": [32_000, 0],
    }
)

benunit_2025 = pd.DataFrame(
    {
        "benunit_id": [1],
    }
)

household_2025 = pd.DataFrame(
    {
        "household_id": [1],
        "region": ["LONDON"],
        "tenure_type": ["RENT_PRIVATELY"],
        "rent": [12_000],
        "council_tax": [1_800],
    }
)

dataset_2025 = UKSingleYearDataset(
    person=person_2025,
    benunit=benunit_2025,
    household=household_2025,
    fiscal_year=2025,
)

sim = Simulation(dataset=dataset_2025)
print(sim.calculate("income_tax", 2025))
```

Each table should contain the ID columns needed to link entities together:

- `person`: `person_id`, `person_benunit_id`, `person_household_id`, plus any person-level variables
- `benunit`: `benunit_id`, plus any benefit-unit variables
- `household`: `household_id`, plus any household-level variables. A single-year dataset also needs `region`, `tenure_type`, `rent` and `council_tax`, which the projection to later years reads

Whatever the data source, keep identifiers to whole numbers from
-2,147,483,648 to 2,147,483,647. A simulation stores them as 32-bit integers,
so within that range the identifiers it returns (for example
`sim.calculate("person_household_id", 2025)`) are the ones in your tables.
Outside it, the simulation gives an `EntityIdWarning` and keeps the low 32
bits of each identifier: the identifiers it returns differ from yours, and so
may anything rebuilt from them.

Each table's identifiers must be its own, and every `person_benunit_id` and
`person_household_id` must name a benefit unit or household of the same year.
A multi-year dataset holds the same people, benefit units and households in
every year, with each person in the same benefit unit and household. Rows can
be in any order: the loader, uprating, the frozen-assumptions reset and
`subsample` match each year's rows to the first year's by exact identifier,
without reordering the caller's tables, and the loader encodes its own copy
of the dataset, leaving yours as it was. An identifier given as text, bytes or
a boolean, a missing or fractional identifier, a repeated identifier, a link
to no group, two identifiers that become the same 32-bit integer, or a later
year with other people, groups or memberships raises
`UKDatasetContractError` (a `ValueError`). Its message names the column, the
year when the data gives one and the first row at fault; it quotes no
identifier.

Use `UKSingleYearDataset` when you have one cross-section and want PolicyEngine
UK to extend it forward using its standard uprating assumptions.

Use `UKMultiYearDataset` when you already have explicit tables for multiple
years and want those year-by-year values loaded as-is. Here `person_2026`,
`benunit_2026` and `household_2026` are tables you supply with the same columns
as the 2025 ones:

```python
dataset = UKMultiYearDataset(
    datasets=[
        dataset_2025,
        UKSingleYearDataset(
            person=person_2026,
            benunit=benunit_2026,
            household=household_2026,
            fiscal_year=2026,
        ),
    ]
)

sim = Simulation(dataset=dataset)
print(sim.calculate("household_net_income", 2026))
```

`Simulation` and `Microsimulation` can also load H5 files from local paths,
Hugging Face URLs, or Google Cloud Storage URLs:

Files written by either `UKSingleYearDataset.save(path)` or
`UKMultiYearDataset.save(path)` can be loaded with `Simulation(dataset=path)`.
The loader detects single-year tables and multi-year groups from the H5 layout.

```python
from policyengine_uk import Microsimulation

sim = Microsimulation(
    dataset="gs://policyengine-uk-data-private/enhanced_frs_2023_24.h5@1.55.10"
)
```

For `gs://` URLs, a numeric suffix after `@` pins an exact GCS generation. A
non-numeric suffix pins the PolicyEngine data version stored in the object's
GCS metadata.

### From survey datasets

For population-level analysis, use survey data:

```{note}
The Enhanced FRS dataset contains representative survey data with weights that allow you to estimate outcomes for the entire UK population.
```

```python
from policyengine_uk import Microsimulation

# Load the Enhanced Family Resources Survey
sim = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5"
)

# Calculate population totals using survey weights
# This gives us an estimate for the entire UK population
total_income_tax = sim.calculate("income_tax", 2025).sum() / 1e9
print(f"Total UK income tax revenue: £{total_income_tax:.1f}bn")
```

## Microsimulation analysis

The `Microsimulation` class extends `Simulation` with survey weights for population estimates.

When constructed from a dataset, `Microsimulation` emits one `UserWarning`
listing omitted Boolean `would_claim_*` inputs that have no formula and default
to `True`, such as `would_claim_uc` and `would_claim_carers_allowance`.
These calculator defaults do not establish benefit eligibility or certify
population take-up rates. Supply take-up assumptions appropriate to the dataset,
or suppress the diagnostic explicitly:

```python
sim = Microsimulation(dataset=dataset, warn_on_missing_takeup_inputs=False)
```

The check counts an input as supplied if it has at least one genuine input
period, including an explicit scenario override. It does not check every year
or record, and it does not verify calibration. The warning leaves inputs and
calculation results unchanged. Plain `Simulation` and situation-built
`Microsimulation` do not emit this diagnostic.

```python
from policyengine_uk import Microsimulation

# Compare baseline and reform
baseline = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5"
)

# Create a scenario that increases the basic rate of income tax to 25%
scenario = Scenario(parameter_changes={"gov.hmrc.income_tax.rates.uk[0].rate": 0.25})
reformed = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5",
    scenario=scenario,
)

# Calculate revenue impact by comparing household net incomes
# When net income falls, government revenue increases
baseline_net = baseline.calculate("household_net_income", 2025)
reformed_net = reformed.calculate("household_net_income", 2025)

# The negative of the income change gives us the revenue change
revenue_change = -(reformed_net - baseline_net).sum() / 1e9
print(f"Additional government revenue: £{revenue_change:.1f}bn")
```

```{note}
Revenue calculations use the accounting identity: when household net income decreases, government revenue increases by the same amount. The identity holds while no behavioural response moves household income. Realised capital gains are part of household income and respond by default to reforms that change the tax on them, including reforms to income tax bands and allowances ([capital gains realisation response](../assumptions/capital-gains-responses.md)), so for those reforms use `gov_balance` instead. Household and distributional results for those reforms count gains no longer realised as income lost, although the gains are deferred rather than lost.
```

```python
# Analyse distributional impact by looking at poverty rates
# in_poverty is a boolean variable, so mean() gives us the share of households in poverty
poverty_baseline = baseline.calculate("in_poverty", 2025).mean()
poverty_reformed = reformed.calculate("in_poverty", 2025).mean()

poverty_change = poverty_reformed - poverty_baseline
print(f"Poverty rate change: {poverty_change:.1%}")
```

## Advanced techniques

### Understanding caching behavior

```{warning}
Variables and parameters are cached once calculated to improve performance, but this can affect dynamic scenarios.
```

```python
# Variables are cached once you calculate them
income_tax = sim.calculate("income_tax", 2025)  # Cached after first calculation
# Subsequent calls return the cached value unless inputs change

# To insert new values, use set_input with arrays
current_income = sim.calculate("employment_income", 2025)
new_income = current_income * 0 + 35_000  # Create array with new values
sim.set_input(
    "employment_income", 2025, new_income
)  # This will invalidate related caches

# Parameters are also cached when requested
parameters = sim.tax_benefit_system.parameters(2025)  # Cached for 2025

# Applying a scenario clears these caches, so it takes effect at once:
scenario = Scenario(parameter_changes={"gov.hmrc.income_tax.rates.uk[0].rate": 0.25})
scenario.apply(sim)
# After calling a parameter's own update method, drop the calculated values:
sim.drop_computed_arrays()
```

### Moving stored values

`Simulation.move_values(source, target)` transfers stored values between variables
on the same entity. Ordinary transfers select the source's physical default
slots, including stored values hidden by neutralisation. Named branch overrides
remain in place; a source with only named overrides produces no transfer.
The method visits each distinct immediate registered simulation and then the
calling simulation, writing to each simulation's current recipient branch.
It does not recursively visit nested simulations.

All selected amounts are snapshotted before recipient writes begin. Finite
periods are replayed from shortest to longest, followed by eternity. Requests
with the same calendar extent form one group. PolicyEngine Core handles the
target's type conversion and period allocation, so a shorter observation can
constrain the residual amount allocated from a longer observation.

A group's source default slots are removed only after every request has a
recorded, surviving recipient input. An ignored or cache-only recipient write
raises an error and retains the unfinished group's source inputs. If a recipient
handler raises after partially writing, accepted target writes remain; earlier
completed groups also remain moved. This operation does not roll back arbitrary
handler side effects or restore invalidated calculated caches.

A failed automatic transfer during `Simulation` construction propagates its
exception and prevents construction from returning a simulation. If you catch
an error from a manual `move_values` call on an existing simulation, discard
that simulation and rebuild it from the original inputs before calculating
results. Accepted target writes and retained source inputs can otherwise
coexist after the failure.

Capital-gains transfers retain their separate provenance-aware path.

### Calculating multiple variables efficiently

Instead of calculating variables one by one, you can get multiple results at once using the built-in `calculate_dataframe` method:

```python
# Get multiple variables in a single DataFrame
variables = [
    "employment_income",
    "income_tax",
    "universal_credit",
    "household_net_income",
]
results_df = sim.calculate_dataframe(variables, 2025)

# This gives you a DataFrame with columns for each variable
print(results_df.head())
print(f"Average net income: £{results_df['household_net_income'].mean():.2f}")
```

### Working with different time periods

```python
# Multi-year analysis to see how income changes over time
years = [2023, 2024, 2025]
income_by_year = {}

for year in years:
    income_by_year[year] = sim.calculate("household_net_income", year)

# Compare average household income across years
for year in years:
    avg_income = income_by_year[year].mean()
    print(f"{year}: £{avg_income / 12:.2f} per month")
```

### Mapping variables to different entities

Some variables can be calculated at different levels:

```python
# Calculate employment income at different entity levels
# Individual level - one value per person
person_income = sim.calculate("employment_income", 2025)
print(f"Average personal employment income: £{person_income.mean():.2f}")

# Household level - sums all employment income within each household
household_income = sim.calculate("employment_income", 2025, map_to="household")
print(f"Average household employment income: £{household_income.mean():.2f}")

# Benefit unit level - sums employment income within each benefit unit (family)
benunit_income = sim.calculate("employment_income", 2025, map_to="benunit")
print(f"Average benefit unit employment income: £{benunit_income.mean():.2f}")
```

### Using custom weights

For microsimulation with custom weights:

```python
# Access and modify survey weights for sensitivity analysis
weights = sim.get_weights("income_tax", 2025)
modified_weights = weights * 1.1  # Increase all weights by 10%

# Calculate population total with modified weights
values = sim.calculate("income_tax", 2025, use_weights=False)
weighted_total = (values * modified_weights).sum()
print(f"Total with 10% higher weights: £{weighted_total / 1e9:.1f}bn")
```

`use_weights=False` gives a plain NumPy array, one value per person, benefit unit or household, in place of a weighted series.

### Subsampling a microsimulation

`subsample` cuts a simulation built from a dataset down to a weighted random sample of its households:

```python
sim = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5"
)
sim.subsample(n=10_000, seed=0, time_period=2026)
```

It draws `n` households with replacement, each with probability proportional to its weight in `time_period` (with the default `quantize_weights=True`), and keeps every household drawn at least once, with its benefit units and people. So the sample holds at most `n` households. A household's new weight is proportional to the number of times it was drawn, and the total household weight of every year is unchanged. The values the simulation was given are kept for the sampled records; results are calculated again on the sample, so population estimates then carry sampling error.

The simulation's `baseline` and `dataset` are replaced with copies cut down to the same households; the objects they held before are left as they were. The `dataset` holds the rows of the dataset the simulation was built from, so it holds whole years only and does not include values set with `set_input` after the simulation was built. The same `seed` always draws the same households.

### Recorded birthday months

With the standard input carry-over settings, a population dataset's recorded
`months_since_last_birthday` continues to apply beyond its projected years.
Sampling households then preserves each retained person's recorded birthday
position, including the value used to calculate their State Pension. A later
input replaces the earlier observation; a future-only input does not apply
backwards.

The recorded value identifies the position within the year. `date_of_birth`
also uses the person's modelled age for that year. Data without an applicable
birthday observation retains the existing weighted birthday draw.

## Debugging simulations

When simulations don't behave as expected:

```{tip}
Trace through calculations step by step to understand how PolicyEngine UK derives results. Each complex variable builds on simpler components.
```

```python
# Check individual components to understand the tax calculation
# These help you trace through how income tax is calculated step by step
employment_income = sim.calculate("employment_income", 2025).mean()
personal_allowance = sim.calculate("personal_allowance", 2025).mean()
adjusted_net_income = sim.calculate("adjusted_net_income", 2025).mean()
income_tax = sim.calculate("income_tax", 2025).mean()

print(f"Employment income: £{employment_income:.2f}")
print(f"Personal allowance: £{personal_allowance:.2f}")
print(f"Adjusted net income: £{adjusted_net_income:.2f}")
print(f"Income tax: £{income_tax:.2f}")

# Verify the household composition was interpreted correctly
avg_age = sim.calculate("age", 2025).mean()
children_per_household = sim.calculate(
    "benunit_count_children", 2025, map_to="household"
).mean()
print(f"Average age: {avg_age:.1f} years")
print(f"Average children per household: {children_per_household:.1f}")
```

## Comparing simulations and analysing dependencies

PolicyEngine UK provides utilities for comparing simulations and understanding variable relationships:

### Fetching variable dependencies

The `get_variable_dependencies` method helps you understand what variables feed into a calculation:

```python
from policyengine_uk import Microsimulation

sim = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5"
)

# Get direct dependencies of income tax
deps = sim.get_variable_dependencies("income_tax")
# Returns: ['income_tax_before_winter_fuel_payment_charge', 'winter_fuel_payment_charge']

# Get dependencies up to 3 levels deep to see the full calculation tree
deep_deps = sim.get_variable_dependencies("income_tax", depth=3)
# Returns expanded list including dependencies of dependencies
```

This is particularly useful for debugging unexpected results or understanding the full impact of policy changes.

### Comparing baseline and reformed simulations

Calculate the same variables in each simulation with `calculate_dataframe`, then subtract:

```python
from policyengine_uk import Microsimulation, Scenario

baseline = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5"
)
scenario = Scenario(parameter_changes={"gov.hmrc.income_tax.rates.uk[0].rate": 0.25})
reformed = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5",
    scenario=scenario,
)

variables = baseline.get_variable_dependencies("income_tax", depth=1)
before = baseline.calculate_dataframe(variables, 2029)
after = reformed.calculate_dataframe(variables, 2029)

# One column per variable: the reformed value minus the baseline value.
# On a Microsimulation the result keeps the survey weights, so
# change.sum() gives weighted totals.
change = after - before
```

Use variables of one entity whose values are amounts. `after - before` fails for true/false, text and category columns, and `calculate_dataframe` puts every column on the entity of the first variable in the list (or the one named by `map_to`): person values are added up within each benefit unit or household, and benefit-unit or household values are copied to every member, so a weighted sum of a copied column counts each group once per member.

This makes it easy to trace through exactly how a reform affects different components of the tax and benefit system.

## Performance tips

```{tip}
- Use `Microsimulation` for population analysis, `Simulation` for household-level work
- Calculate multiple variables in batches rather than individually  
- For large datasets, consider calculating subsets first to verify your logic
- Cache simulation results when running the same calculation multiple times
```

The simulation system is designed to be flexible and powerful. Start with simple examples and gradually build up to more complex analyses as you become familiar with the structure and capabilities.


## Rent paid to a resident householder

Two annual person inputs describe a boarder or lodger's known circumstances:

| Input | Values | Meaning |
| --- | --- | --- |
| `householder_relationship` | `UNKNOWN`, `CLOSE_RELATIVE`, `NOT_CLOSE_RELATIVE`, `PARENT` | The person's relationship to the resident householder. Use `PARENT` when the householder is this person's parent. A parent is also a statutory close relative. |
| `householder_rent_agreement_type` | `UNKNOWN`, `COMMERCIAL`, `NON_COMMERCIAL` | Whether this person's occupation agreement with the householder has a commercial basis. |

For example, supply an adult son's relationship separately from his rent payment:

```python
"son": {
    "age": {2026: 30},
    "rent_paid_as_boarder": {2026: 5200},
    "householder_relationship": {2026: "CLOSE_RELATIVE"},
    "householder_rent_agreement_type": {2026: "COMMERCIAL"},
}
```

These inputs describe rent owed to the household head by people outside the head's
benefit unit. Record the amount owed in `personal_rent` or `benunit_rent` and
the actual payments in `rent_paid_as_boarder` or `rent_paid_as_lodger`. Use
`liable_for_share_of_household_rent` to record a separate joint tenancy with the
external landlord. Enter claimant and partner roles separately.

The agreement type can carry forward between years. With no current payment,
the model checks for rent owed above the family's share of the external tenancy.
For example, if the council share is £10,400 and the tenant owes £13,000 in
total, the known agreement still applies to £2,600 of unpaid rent. When the
agreement ends, record zero board and lodging payments and only the rent still
due. The old classification alone does not create a liability.

A known relationship of either member of a claimant couple applies to both for the
statutory partner test. A non-paying adult child remains
subject to the ordinary non-dependant rules. A non-paying partner inferred from a
payer shares a known noncommercial agreement unless that partner has their own
supplied agreement classification.

Both inputs default to `UNKNOWN`. With no supplied facts, the model retains its
existing assumption that a boarder or lodger is unrelated and pays under a commercial
agreement. `UNKNOWN` does not establish either fact. The model does not infer a close
relationship from ages, family membership, or a board payment. A payment to a relative
can be commercial; the two inputs answer separate questions.

Housing Benefit and Council Tax Reduction treat a resident-close-relative payer or a
known noncommercial payer as a non-dependant, subject to the other exemptions. Universal
Credit excludes a commercial payer from its non-dependants even when that payer is a
relative. The payer's own housing support is barred for a known resident-close-relative
payment or noncommercial agreement. These rules leave actual payments, received rent,
and gross personal/family rent expenses recorded.

For shared homes, `uc_non_dependant_first_treated_by` records which UC claim
first counted a person. Choose `HOUSEHOLD_HEAD_FAMILY` or `OTHER_JOINT_OCCUPIERS`
(the first eligible joint tenant outside the household head's family; never a
lodger or a family with its own separate rent). With `NOT_KNOWN` (default) or a
claim that cannot count the person, a claiming lodger or separate-rent family
keeps the adults recorded in its own family. For anyone else the model tries the
head's family first, then other joint tenants in benefit unit order. This order
is a modelling assumption. A family counts as claiming even if its earnings
reduce the award to nil, so set `would_claim_uc` to `false` for a head who
doesn't claim.
[Schedule 4 paragraph 9(2)(f)](https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9)
requires a single claim but gives no priority when the history is missing.
Someone away on operations (`is_away_on_armed_forces_operations`) keeps a room only in
their own parent's claim. Recorded in the parent's family, they count there or nowhere.
Recorded alone, they count in the claim that the history names. In a family of their
own, enter `is_claimant_or_partner` for both partners. If only the partner at home has
it, the model takes that partner for the parent, and no claim keeps the room.

`uc_non_dependant_claim` gives the selected unit's position in the home,
starting at one. Zero or a position past the last unit means no claim counts
the person as a non-dependant. A renter's own child still counts as a dependant.
If a child is temporarily away in another adult's home, the model uses the
claimant's home to locate the family's claim.

Give explicit claimant roles and mark the non-dependant `is_parent` when
recorded with their children in a renter's unit. If the householder is a
claimant in that unit, set `householder_relationship: PARENT` on their own
child to keep the child with them. A child marked `is_placed_for_adoption`
stays with the adopter. Otherwise the model assumes the claimant and partner
are responsible unless only other adults are marked as parents. If a claimant
is marked as a parent too, a child with no recorded relationship stays with the
claimant. If that claimant is the householder or their partner, set
`householder_relationship: NOT_CLOSE_RELATIVE` on the non-dependant's child to
keep the child with the non-dependant. A qualifying young person who is a
dependant follows the responsible adult along with their own child. When
parents count in different claims, the child's own
`uc_non_dependant_first_treated_by` selects a claim that counts a responsible
adult who still lives in the home and can count the child. A patient in
hospital for more than 52 weeks cannot match that history. Enter the history
for every child in the family. If there is no
match, the first eligible claim in benefit unit order counts the child,
preferring a responsible adult who still lives there. A child left at home
can still keep a room when every parent entered is absent. If no claim can count the child,
or no claim counts the responsible adult, no claim counts the child. The same
rules identify who qualifies for the
[under-five exemption](https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/16).
They cover housing costs only. The child element, work allowance and benefit cap
still treat every child in a unit as the claimant's.

When a renter owes rent to someone in the home,
[Schedule 4 paragraph 9(2)(e)](https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9)
excludes the payee and members of the payee's household. The model includes
the householder, their partner, resident close relatives and any other adult
recorded in the householder's family. Use `householder_relationship` to record a
relative in another unit, or `NOT_CLOSE_RELATIVE` for an adult in the
householder's family who lives in another household.
A payment to a resident parent does not create this liability under
[Schedule 2 paragraph 5](https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5).

For Housing Benefit and Council Tax Reduction, a known commercial agreement with
the head excludes an unrelated lodger from the head's non-dependants. The lodger
can still count for another joint tenant they normally live with, even as an adult
child in that tenant's benefit unit. Housing Benefit and Universal Credit
exclude the lodger's own bill from the tenant's claim. Housing Benefit counts
the commercial lodger as an occupier for bedroom entitlement in either unit.
Use `non_dependant_normally_resides_with` to specify which tenants they live with.
For Housing Benefit, sharing just a bathroom, toilet or communal area does not
establish residence under regulation 3(4). Under the English pensioner scheme,
the English Default Scheme and Welsh Council Tax Reduction, a joint tenant who
owes the head rent under a non-commercial agreement counts as the head's
non-dependant. The English Default Scheme and Wales disregard that payment
when calculating the working-age head's income.
With both facts unknown, the existing commercial exclusion applies to all tenants.
Housing Benefit counts a couple as sharing a room only in claims that include both
partners.

Also supply `householder_relationship` on each child or qualifying young person
the claimant or partner is responsible for, even if the child pays no rent.
When the resident landlord is the parent of a child under 16, set `PARENT` on
the child. Housing Benefit regulation 9(1)(d) excludes the claimant's liability
to that landlord regardless of the relationship between the adults.
Universal Credit Schedule 2 paragraph 5(1)(c)(iii) covers both `PARENT` and
`CLOSE_RELATIVE` for children and qualifying young people in Great Britain and
Northern Ireland. For example, a child's adult half-sibling through their other
parent can trigger this Universal Credit rule without triggering the Housing
Benefit parent rule.

`housing_benefit_eligible_rent` and
`uc_eligible_rent` record the gross amount meeting these liability tests before caps
and other reductions. The exclusion covers arrears as well as amounts paid. A joint
tenant keeps their liability to the external landlord and the tenure of that rent.
Meals supplied under an excluded board agreement do not reduce the surviving
tenancy's eligible rent for Housing Benefit. By default the family setting
`meals_included_in_rent` applies to everyone. The model skips the charge for
each person whose board is excluded. If all board is excluded, the default
meals deduction for the family is zero.
When meals are specified and a known agreement is wholly unpaid, the model
assumes the meals come with that agreement. If the surviving tenancy supplies
meals itself, or agreements cover different people, set
`housing_benefit_meals_in_eligible_rent` for each person to `NONE`,
`BREAKFAST_ONLY`, `FEWER_THAN_THREE_A_DAY` or `AT_LEAST_THREE_A_DAY`.

The model reserves their share of the household rent before apportioning the rest
of a supplied family total using personal expenses. Supply the programme's
eligible-rent variable directly when the eligible amount is known independently.

Working-age Housing Benefit and the English default and Welsh working-age Council
Tax Reduction schemes disregard payments from the head's own non-dependants
identified by these facts. For mixed receipts, the model allocates rent tax in
proportion to gross payments, limiting each share to between zero and one. The
Welsh working-age calculation without Universal Credit deducts the tax on counted
receipts after taking account of any personal allowance used by earnings.

Pension-age rules retain their board and lodging income calculation. Scottish
working-age Council Tax Reduction already omits home-letting income from its
income list. Local English schemes retain the model's shared income conventions.
With both facts unknown, the model preserves supplied rent and legacy letting
income values, including negative amounts.

Dataset producers and callers can export both inputs as annual person columns, with
the enum names above. Supported H5 files, copies, input frames and household extraction
retain the supplied facts. This change does not infer `RELHRP`, classify agreements in
survey records, migrate existing releases, or measure population effects. Producers must
supply verified relationship and agreement classifications for those uses.

## Childcare charges for London Council Tax Reduction

In Newham from 2023–24 and Merton and Kingston upon Thames from 2025–26,
record `childcare_expenses` **on each child receiving care**. A parent total
alone gets the one-child limit of £175 a week. The £300 limit requires
positive charges on at least two children. Avoid counting the same spending twice.

For example, a 35-year-old lone parent in Merton earns £34,000 working 35 hours
a week in 2026–27, has children aged three and five, pays £2,000 council tax
and claims no Universal Credit. Entering £15,600 on the parent deducts £9,100
and gives £1,479.54 of reduction. Entering £7,800 on each child deducts £15,600
and covers the full £2,000 bill.

Keep total spending intact for other benefits. Enter the eligible portion as
`council_tax_reduction_eligible_childcare_expenses` on the same person if only
some care counts. Include only care before the first Monday in September
following the fifteenth birthday (sixteenth if disabled). A supplied
`date_of_birth` can establish that the whole year qualifies. Enter zero if
none qualifies. A zero on an older child with no qualifying care does not
make spending recorded on a parent count towards the £17.10 test.

A non-working partner can qualify through the ESA component included in
the applicable amount, even after contributory ESA ends. Enter the past
main-phase claim and capability decision where applicable. Credits alone
do not establish a decision. For the separate 196-day route, set
`limited_capability_for_work_for_196_days` on the partner.

Set `council_tax_reduction_claim_before_april_2017` for a continuous Newham
claim starting before 6 April 2017. Through 2025–26 its two-child limit then
applies to births from 1 April 2018. Set family premium protection separately.
Families where either applicant or partner has a trading loss retain the
previous assessment pending #3536.


## Comparing Council Tax Reduction sources

The final `council_tax_benefit` award can use the simulated scheme, a reported
reduction, or zero when another claim in the household is simulated. Inspect
that choice per benefit unit with:

```python
from policyengine_uk.utils.council_tax_benefit_sources import (
    council_tax_benefit_sources,
    compare_council_tax_benefit_sources,
)

sources = council_tax_benefit_sources(simulation, 2026)
comparison = compare_council_tax_benefit_sources(reform.baseline, reform, 2026)
```

The first frame contains `source` and the actual final `amount`, indexed by
benefit-unit identifier. `SIMULATED` means a claimant uses its simulated scheme;
`REPORTED` includes a claimant's report after any joint-liability cap, and a
non-claimant's report where no household claim is simulated. `SUPPRESSED` means
a non-claimant gets zero because a household claim is simulated. These labels
describe the selected branch even when an amount is zero.

The comparison contains `baseline_source`, `reform_source`, `source_changed`,
`baseline_amount` and `reform_amount`. It flags equal-amount source switches;
a cash change alone does not set the flag. Supply both simulations explicitly:
the single-simulation helper makes no claim about a change. The two populations
must have unique, identically ordered person, benefit-unit and household
identifiers, memberships and roles. The helpers return detached frames and
recompute the diagnostic on each call.

These diagnostics support one calendar year and the standard final award
formula, including Scottish selection and parameter reforms. They reject
neutralized, wrapped or replaced final formulas and any visible stored final-award input
or override, including an earlier or future year's input and a readable parent
branch's input. This includes reforms that disable simulated benefits by setting
the final award directly. Ordinary `council_tax_benefit_reported` person inputs
remain supported; dataset loaders preserve that column name. A dataset that
instead supplies `council_tax_benefit` supplies an override and is rejected.

The diagnostic identifies a computational source switch, not a policy effect.

A reform can move a claim between a scheme the model simulates and one it does
not. A small Universal Credit award, for example, takes a mixed-age couple in
England out of the pension-age scheme. The gap between the simulated and the
reported reduction is not an effect of the reform, and the model cannot work out
what the other scheme would pay. So `council_tax_benefit` keeps the family's
current-law reduction, within the bill after the reform. Current law is worked out
on the inputs the simulation has at the time, so a change of pay made to measure
a marginal rate is not taken for an effect of the reform. `reform_source` and
`source_changed` still show the scheme the reform puts the family under. This
needs a simulation that holds its own current law, as one built with a reform
does. It can miss a real gain or loss, where the two schemes would pay different
amounts, or where the reform also changes the pension-age reduction itself. A
reform made by setting inputs, such as take-up, changes them on both sides, so
a claim it moves still switches source. So does a claim that a labour supply
response moves by changing pay.

## Guardian's Allowance inputs

Guardian's Allowance uses three annual Person variables. Supply
`is_entitled_to_guardians_allowance` only for the actual legal holder whose claim
and statutory conditions have been established. Child Benefit entitlement is
required in law; Child Benefit cash can be zero after a payment opt-out. The
model does not determine orphan eligibility from household relationships.

For an entitled holder who also receives full-rate cash, supply
`guardians_allowance_full_rate_child_weeks`: 52 is a steady one-child 52-week
reference, 104 is two such children. Computed cash is verified for UK tax years
2024–2026. The ordinary annual parameter convention uses the statutory rate in
force on 30 April; this is not an exact weekly payment ledger.

An authoritative direct `guardians_allowance` input, including zero, overrides
calculation for the whole Person array. It can record a distinct lawful payee,
prison-adjusted, frozen-abroad or mixed-rate cash. Record entitlement separately
on its legal holder. This does not introduce sparse per-person mixing of
reported and calculated cash. Do not include the same payment in
`miscellaneous_income` or another income report.

See [Guardian's Allowance](../programs/gov/hmrc/guardians-allowance.md) for the
qualified-fact, rate-window and historical interaction limits.

## English council tax joint liability

The model can use verified person-level interests and statutory disregard facts
when it decides who is liable for an English household's council tax. These
facts apply before a Council Tax Reduction scheme assesses the claim.

Set `council_tax_resident_interest` to the resident's first applicable class under
[LGFA 1992 section 6(2)](https://www.legislation.gov.uk/ukpga/1992/14/section/6):

| Value | Recorded fact |
| --- | --- |
| `FREEHOLDER` | Resident with a freehold interest |
| `NON_INFERIOR_LEASEHOLDER` | Resident with a leasehold interest not inferior to another resident's |
| `STATUTORY_SECURE_OR_INTRODUCTORY_TENANT` | Resident in this statutory tenancy class |
| `CONTRACTUAL_LICENSEE` | Resident with a contractual licence |
| `RESIDENT_ONLY` | Other resident |
| `UNKNOWN` | Interest not established |

Household tenure alone cannot identify each person's interest. The model uses
these classes only when every resident aged 18 or over has a known class.
Otherwise it retains its household-head, partner and rent-sharing inference.
The existing limitation for non-resident owners remains.

Set `council_tax_liability_disregard_category` from the complete applicable
statutory qualification:

- `SEVERELY_MENTALLY_IMPAIRED` means the permanent severe impairment, medical
  certificate and prescribed qualifying conditions of
  [Schedule 1 paragraph 2](https://www.legislation.gov.uk/ukpga/1992/14/schedule/1/paragraph/2)
  and [SI 1992/548 article 3](https://www.legislation.gov.uk/uksi/1992/548/article/3)
  are satisfied. A disability benefit receipt alone does not prove this.
- `STUDENTS_ETC` means the applicable student, language-assistant, apprentice,
  student-nurse or youth-trainee conditions in
  [paragraph 4](https://www.legislation.gov.uk/ukpga/1992/14/schedule/1/paragraph/4)
  and [the Order](https://www.legislation.gov.uk/uksi/1992/548/schedule/1)
  are satisfied. The full-time course route also tests establishment, duration,
  weeks, hours and work experience. HE/FE enrolment, a full-time flag or a
  Universal Credit education status alone does not prove these conditions.
- `NOT_DISREGARDED` records verified absence of those disregards.
- `UNKNOWN` means the qualification is not established. The model imputes none
  of these categories.

A disregarded person is also left out of the count behind
`council_tax_discount_rate`, in England, Wales and Scotland. For the statutory
disregards with no category here, such as a resident carer, set
`has_other_council_tax_discount_disregard` to true.

`SEVERELY_MENTALLY_IMPAIRED` and `has_other_council_tax_discount_disregard` also
mean that Council Tax Reduction makes no deduction for that person as another
resident's non-dependant, except in Westminster's working-age scheme.
[Oxford's working-age scheme](https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27)
accepts every discount disregard under paragraph 47, including `STUDENTS_ETC`
and a foreign language assistant entered through
`is_relevant_person_for_council_tax_exemption`.
[The national pension-age rule](https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8)
excludes some students, including in Oxford. Where this narrower rule applies,
set `has_other_council_tax_discount_disregard` too for a disregarded
student nurse or youth trainee. For an apprentice, `is_apprentice` beside
`STUDENTS_ETC` is enough.

For a student, or someone treated like one, also set
`is_relevant_person_for_council_tax_exemption`. A home where every adult is a
student is exempt, but `STUDENTS_ETC` alone gives only the discount, because it
includes apprentices, student nurses and youth trainees.

Within the highest applicable interest class, the model removes disregarded
people only when every primary member's category is known and the group contains
both disregarded and ordinary members. All-disregarded primary groups stay
jointly liable under section 6(3). A sole student owner therefore retains primary
liability beside an ordinary lodger with a lower interest. A resident spouse or
cohabiting partner can acquire liability under
[section 9](https://www.legislation.gov.uk/ukpga/1992/14/section/9), unless that
partner has a qualified paragraph 2 or 4 disregard. An unknown partner category
keeps the existing inclusion assumption.

Both inputs describe a constant status during the modeled year. Core carries
earlier supplied values forward; callers update them when circumstances change.
There is no daily proration. The source qualification and tests cover model
years 2015 onward; this is not a new 2026 English rule. Wales, Scotland, Northern
Ireland and UNKNOWN-country calculations retain their existing rules.

These are property and statutory qualification facts, rather than overrides of
CTR income, eligibility or an award. An explicit
`council_tax_reduction_liable_person` input remains an authoritative final
override: its caller must supply the liability after the statutory rules.
Existing datasets without the new facts keep their legacy treatment; no release
is reclassified or population effect measured here. Council tax inputs continue
to describe the actual bill after discounts and exemptions.
