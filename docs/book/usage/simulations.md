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

**Households** group people who live together:
```python
"households": {
    "home": {
        "members": ["sarah", "tom"],
        "rent": {2025: 11_400},  # Annual rent.
        "council_tax": {2025: 1_800},  # Annual council tax.
    }
}
```

Every person ends up in one benefit unit and one household. In a situation
with a `people` or `person` section, omitting `benunits` or `households`
puts everyone in one group of that type. If you supply a group section,
the simulation gives each unlisted person a group of their own with
default inputs. An empty section gives everyone a group of their own.
The two sections apply these rules independently. Flat variable arrays
create one singleton of each group type per person.
When axes expand the population, IDs are unique within each entity type.

```{warning}
If you supply an input for a variable normally calculated by a formula,
Core uses the variable’s default in rows with no supplied value for that
period and skips the formula. This applies to both supplied and generated
groups.
To combine calculated values with overrides, first calculate the variable
without overrides, then supply the combined values for every row.
```

For a single entity, you can use `person`, `benunit` or `household` in
place of its plural section. The shortcut uses the singular key as the
entity ID. Supply either the singular or the plural form of each entity.
In an explicit entity situation, unknown sections or variables, inputs on
the wrong entity, and duplicate or undeclared members raise
`SituationParsingError`.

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

## Simulating policy scenarios

To test policy changes, create a scenario and apply it to your simulation.
This example raises the 2025–26 Universal Credit standard allowance for a
single claimant aged 25 or over from £400.14 to a hypothetical £500 per
assessment period. [Universal Credit Regulations 2013, regulation 36](https://www.legislation.gov.uk/uksi/2013/376/regulation/36/2025-04-07)

```{note}
Scenarios create reformed simulations without modifying your original baseline simulation. This allows easy comparison between policy options.
```

```python
from policyengine_uk import Scenario

scenario = Scenario(
    parameter_changes={
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": 500
    }
)
reformed_sim = Simulation(situation=situation, scenario=scenario)

# Compare the monthly standard allowance in both simulations.
baseline_amount = sim.calculate("uc_standard_allowance", 2025)[0] / 12
reformed_amount = reformed_sim.calculate("uc_standard_allowance", 2025)[0] / 12
print(
    f"Standard allowance increase: £{reformed_amount - baseline_amount:.2f} per month"
)
```

## Working with families and children

Family situations require more detailed setup:

```{important}
When you describe a family, list the children in the same benefit unit as their parents.
```

```python
family_with_children = {
    "people": {
        "parent": {
            "age": {2025: 35},
            "employment_income": {2025: 28_000},
            "childcare_expenses": {2025: 7_200},
        },
        "partner": {"age": {2025: 33}, "employment_income": {2025: 12_000}},
        "child_1": {"age": {2025: 7}},
        "child_2": {"age": {2025: 4}},
    },
    "benunits": {"family": {"members": ["parent", "partner", "child_1", "child_2"]}},
    "households": {
        "home": {
            "members": ["parent", "partner", "child_1", "child_2"],
            "rent": {2025: 9_600},
        }
    },
}

family_sim = Simulation(situation=family_with_children)

# Read the annual values for the benefit unit.
child_benefit = family_sim.calculate("child_benefit", 2025)[0]
childcare_support = family_sim.calculate("uc_childcare_element", 2025)[0]

print(f"Child Benefit: £{child_benefit:.2f} per year")
print(f"Universal Credit childcare element: £{childcare_support:.2f} per year")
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

- `benunit_id__<year>` and `household_id__<year>` name each person's benefit
  unit and household. Without them, `person_benunit_id__<year>` and
  `person_household_id__<year>` name them; with neither, each person is a
  benefit unit and household of their own.
- A benefit unit or household variable takes the value on its members' rows,
  which must all hold the same value.
- Identifiers are whole numbers, and each person's `person_id` is their own.
- The simulation's `dataset` is the `UKMultiYearDataset` the frame describes,
  with a year for each year the frame gives values for (identifier columns
  hold for every year, so they add none). Values for a month or another
  period that is not one year are set on the simulation directly. A variable
  given for both months and the year is set column by column in the frame's
  order, since a year's value is spread over the months not already set.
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

```{important}
The model stores `person_household_id` and `person_benunit_id` as 32-bit
floats, which round identifiers of `2**24` (16,777,216) or more, so a frame
exported from a simulation with large identifiers holds them rounded. The
loader takes the groups from the exact `household_id` and `benunit_id` columns,
which also keeps an exported frame saved as CSV loading correctly. It refuses a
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
        "rent": [9_600],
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
- `household`: `household_id`, plus any household-level variables

Whatever the data source, keep identifiers to whole numbers from
-2,147,483,648 to 2,147,483,647. A simulation stores them as 32-bit integers,
so within that range the identifiers it returns (for example
`sim.calculate("person_household_id", 2025)`) are the ones in your tables.
Outside it, the simulation gives an `EntityIdWarning`: the identifiers it
returns differ from yours, and so may anything rebuilt from them.

Benefit-unit and household rows can be in any order. The loader aligns each
year's group inputs by its ID column to the simulation's sorted group IDs;
person rows keep their supplied order. This alignment does not reorder the
caller's tables. Multi-year tables must still describe the same population.

Use `UKSingleYearDataset` when you have one cross-section and want PolicyEngine
UK to extend it forward using its standard uprating assumptions. Include
`region`, `tenure_type` and `rent` in the household table for rent uprating.

Use `UKMultiYearDataset` when you already have explicit tables for multiple
years and want those year-by-year values loaded as-is:

```python
person_2026 = person_2025.assign(age=[36, 8], employment_income=[33_000, 0])
household_2026 = household_2025.assign(rent=[9_900], council_tax=[1_850])

dataset = UKMultiYearDataset(
    datasets=[
        dataset_2025,
        UKSingleYearDataset(
            person=person_2026,
            benunit=benunit_2025,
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

The `Microsimulation` class extends `Simulation` with survey weights for population estimates:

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
# in_poverty is a boolean variable, so mean() gives us the poverty rate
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

# Set new income inputs and invalidate related caches.
current_income = sim.calculate("employment_income", 2025)
new_income = current_income * 0 + 35_000
sim.set_input("employment_income", 2025, new_income)

# Apply a parameter change to the built simulation and recalculate.
sim.apply_parameter_changes({"gov.hmrc.income_tax.rates.uk[0].rate": 0.25})
income_tax = sim.calculate("income_tax", 2025)
```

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
results_df = sim.calculate_dataframe(variables, 2025, map_to="household")

# Each row represents one household.
print(results_df.head())
print(f"Average net income: £{results_df['household_net_income'].mean():.2f}")
```

### Working with different time periods

Use a year such as `2026` for an annual input and a month such as
`"2026-01"` for a monthly input. A scalar input uses the default input
year, 2025. An input period shorter than the variable's definition period
raises `SituationParsingError` in variable dictionaries and on axes.
Core recognises the special period `ETERNITY`. UK variables have dated
definition periods, so that key raises `SituationParsingError` at the input.

You can also give an annual total for a monthly flow such as
`electricity_consumption_kwh`. An input of 1,200 kWh for 2026 gives
100 kWh each month. If you also supply 210 kWh for January, the remaining
11 months get 90 kWh each. Within an entity section, the order of the
keys makes no difference.
If you supply all 12 months, their sum must match any annual total you give.
With January alone, the electricity input carries forward to later months.
Earlier months use its unknown-consumption default of −1.

```{warning}
When combining annual and monthly inputs for the same variable across
households, give each household the same month keys, with its own values.
Core fills an omitted row with the variable's default when another
household supplies that month. The annual split then counts that default
as an input for that month.
```

When reading values, `calculate` sums a monthly flow over a year and
divides an annual flow by 12 for a month. For stocks, a year read takes
the last month and a month read takes the full year's value. Use
`calculate_add` or `calculate_divide` to request arithmetic explicitly,
including on stocks. `calculate_add` requires a period at least as long
as the variable's definition period. `calculate_divide` takes an annual
variable and a one-month or one-year period. All three methods use
`simulation.default_calculation_period` (2025 by default) if you omit
the period. An unknown variable passed to `calculate` raises `ValueError`.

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

Use `map_to="person"`, `map_to="benunit"` or `map_to="household"`
to choose the entity for the result. Mapping from people to a group
sums the members' values. Mapping from a group to people repeats the
group's value for each member. Between group types, the simulation
shares each source group's value equally among its members and sums
those shares in each destination group. An unknown entity key raises
`KeyError`.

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

Given a `Microsimulation` named `sim`, you can use custom weights:

```python
# Increase all survey weights by 10%.
weights = sim.get_weights("income_tax", 2025)
modified_weights = weights * 1.1

# Calculate the total with the modified weights.
unweighted_values = sim.calculate("income_tax", 2025, unweighted=True)
weighted_total = (unweighted_values * modified_weights).sum()
print(f"Total with 10% higher weights: £{weighted_total / 1e9:.1f}bn")
```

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

# Verify the household composition.
avg_age = sim.calculate("age", 2025).mean()
children_per_household = sim.calculate(
    "is_hbai_dependent_child", 2025, map_to="household"
).mean()
print(f"Average age: {avg_age:.1f} years")
print(f"Average HBAI dependent children per household: {children_per_household:.1f}")
```

## Comparing simulations and analysing dependencies

PolicyEngine UK provides utilities for comparing simulations and understanding variable relationships:

### Fetching variable dependencies

The `get_variable_dependencies` method helps you understand what variables feed into a calculation:

```python
from policyengine_uk import Microsimulation

sim = Microsimulation()

# Get direct dependencies of income tax
deps = sim.get_variable_dependencies("income_tax")
# Returns: ['earned_income_tax', 'savings_income_tax', 'dividend_income_tax', 'CB_HITC', ...]

# Get dependencies up to 3 levels deep to see the full calculation tree
deep_deps = sim.get_variable_dependencies("income_tax", depth=3)
# Returns expanded list including dependencies of dependencies
```

This is particularly useful for debugging unexpected results or understanding the full impact of policy changes.

### Comparing baseline and reformed simulations

The `compare` method creates a DataFrame showing differences between simulations:

```python
baseline = Microsimulation()
reformed = Microsimulation()  # Apply your reforms here

# Compare specific variables between simulations
comparison_df = baseline.compare(
    reformed, baseline.get_variable_dependencies("income_tax", depth=1), 2029
)

# The DataFrame has columns for each variable:
# - variable_self: baseline value
# - variable_other: reformed value
# - variable_change: difference between reformed and baseline
```

This makes it easy to trace through exactly how a reform affects different components of the tax and benefit system.

## Performance tips

```{tip}
- Use `Microsimulation` for population analysis, `Simulation` for household-level work
- Calculate multiple variables in batches rather than individually  
- For large datasets, consider calculating subsets first to verify your logic
- Cache simulation results when running the same calculation multiple times
```

The simulation system is designed to be flexible and powerful. Start with simple examples and gradually build up to more complex analyses as you become familiar with the structure and capabilities.
