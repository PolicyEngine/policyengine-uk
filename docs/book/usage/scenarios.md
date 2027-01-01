# Creating policy scenarios

Use `Scenario` to change policy parameters, apply structural reforms and combine them in a simulation.

## Your first policy scenario

Let's start by creating a scenario that reduces the basic rate of income tax from 20% to 15%:

```python
from policyengine_uk import Scenario, Simulation

# Create a scenario with one policy change
scenario = Scenario(parameter_changes={"gov.hmrc.income_tax.rates.uk[0].rate": 0.15})

# Apply it to a simulation
situation = {
    "people": {"person": {"age": {2025: 35}, "employment_income": {2025: 40_000}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}

sim = Simulation(situation=situation, scenario=scenario)
income_tax = sim.calculate("income_tax", 2025).mean()
print(f"Income tax under 15% basic rate: £{income_tax:.2f}")
```

Under this scenario, this person would pay about £4,115 instead of the current £5,486 - a reduction of about £1,372 per year due to the lower tax rate.

```{note}
Scenarios apply policy changes without modifying your original simulation, allowing easy comparison between different policy options.
```

## Understanding parameter paths

PolicyEngine UK organises policy parameters in a hierarchical structure. Each parameter has a path that describes where it sits in the system:

```python
# Income tax parameters
"gov.hmrc.income_tax.rates.uk[0].rate"  # Basic rate (20%)

"gov.hmrc.income_tax.rates.uk[1].rate"  # Higher rate (40%)
"gov.hmrc.income_tax.allowances.personal_allowance.amount"  # Personal allowance
"gov.hmrc.income_tax.rates.uk[0].threshold"  # Basic rate threshold

# Universal Credit parameters
"gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD"  # Single person allowance
"gov.dwp.universal_credit.elements.childcare.coverage_rate"  # Share of childcare costs covered
"gov.dwp.universal_credit.means_test.work_allowance.with_housing"  # Work allowance

# Child benefits
"gov.hmrc.child_benefit.amount.eldest"  # First child rate
"gov.hmrc.child_benefit.amount.additional"  # Additional children rate
```

```{tip}
You can find parameter paths by exploring the PolicyEngine web app or looking in the `parameters/` directory of the codebase.
```

## Creating comprehensive reform packages

Real policy proposals often involve multiple changes. Here's how to create a comprehensive reform:

```python
# A comprehensive package that increases Universal Credit support while adjusting income tax
welfare_reform = Scenario(
    parameter_changes={
        # Increase UC standard allowances
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": 500,
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_YOUNG": 400,
        "gov.dwp.universal_credit.standard_allowance.amount.COUPLE_OLD": 700,
        # Reduce UC taper rate (less benefit withdrawn per pound earned)
        "gov.dwp.universal_credit.means_test.reduction_rate": 0.50,
        # Increase income tax personal allowance
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": 15_000,
        # Set the basic income tax rate to 22%
        "gov.hmrc.income_tax.rates.uk[0].rate": 0.22,
    }
)

# Test on a working family
family_situation = {
    "people": {
        "parent": {"age": {2025: 30}, "employment_income": {2025: 20_000}},
        # Annual childcare costs, recorded on the child
        "child": {"age": {2025: 5}, "childcare_expenses": {2025: 3_000}},
    },
    "benunits": {"family": {"members": ["parent", "child"]}},
    "households": {
        "home": {
            "members": ["parent", "child"],
            "rent": {2025: 7200},  # Annual rent
        }
    },
}

reformed_sim = Simulation(situation=family_situation, scenario=welfare_reform)

# Calculate the impact of this comprehensive package on the family
uc_amount = reformed_sim.calculate("universal_credit", 2025).mean()
income_tax = reformed_sim.calculate("income_tax", 2025).mean()
net_income = reformed_sim.calculate("household_net_income", 2025).mean()

print(f"Universal Credit: £{uc_amount:.2f} per year")
print(f"Income tax: £{income_tax:.2f} per year")
print(f"Monthly net income: £{net_income / 12:.2f}")
```

## Combining scenarios

```{tip}
You can combine different scenarios using the `+` operator, which is useful for testing different combinations of policies.
```

```python
# Create separate scenarios for different policy areas
tax_scenario = Scenario(
    parameter_changes={
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": 15_000,
        "gov.hmrc.income_tax.rates.uk[0].rate": 0.18,
    }
)

benefits_scenario = Scenario(
    parameter_changes={
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": 450,
        "gov.dwp.universal_credit.means_test.reduction_rate": 0.50,
    }
)

childcare_scenario = Scenario(
    parameter_changes={
        "gov.dwp.universal_credit.elements.childcare.coverage_rate": 0.90
    }
)

# Combine them in different ways
tax_and_benefits = tax_scenario + benefits_scenario
full_package = tax_scenario + benefits_scenario + childcare_scenario

# Test each combination to see how different policy areas interact
# This shows how you can build up complex policies piece by piece
for name, scenario in [
    ("Tax only", tax_scenario),
    ("Benefits only", benefits_scenario),
    ("Tax + benefits", tax_and_benefits),
    ("Full package", full_package),
]:
    sim = Simulation(situation=family_situation, scenario=scenario)
    net_income = sim.calculate("household_net_income", 2025).mean()
    print(f"{name}: £{net_income / 12:.2f} per month")
```

A sum keeps the timing of each part's modifier. A simulation runs the modifiers of the parts set with `applied_before_data_load=True` before it builds its data, and the rest once the data is built, each in the order added. A sum with a part applied before data load applies all of its parameter changes first, before the data is built, with the precedence `+` gives them: changing the parameters rebuilds them, which would discard the edits of a modifier that has already run. The data's projected years then follow every parameter change of the sum. So `no_economic_assumptions + reform` freezes the data and the parameters and applies the reform, and a modifier that edits the data still runs once the data exists. Such a simulation builds its own copy of a `hf://` or `gs://` dataset rather than sharing the cached one, so its baseline and later simulations keep current law's projection. A sum reads `applied_before_data_load=True` only when every part that changes something is applied before data load. `Scenario.parts_by_data_load()` returns what is applied before data load and what is applied after. If you change a sum's `applied_before_data_load` or `simulation_modifier` to another value after making it, the whole sum is applied as one scenario, at the time its own `applied_before_data_load` says.

## Defining structural scenarios

Beyond simple parameter changes, you sometimes need scenarios that make structural modifications to how the tax-benefit system works. Let's walk through how to create these, using examples similar to those in PolicyEngine UK's scenarios module.

### Setting inputs in a simulation modifier

When you pass a scenario to `Simulation` or `Microsimulation`, its modifier runs
after data load by default. Values it stores with `set_input` become inputs in
`simulation.input_variables`. They survive `reset_calculations`, marginal-rate
branches and `apply_dynamics`, and dataset exports include them as inputs.
The simulation drops calculated values after the modifier finishes, so later
calculations use the inputs the modifier left behind. Calculating a variable
inside the modifier does not make that variable an input.
Employment marginal-rate calculations also take the completed scenario's
inputs when the modifier calculated a marginal rate before changing an input.

An input remains fixed when a marginal-rate calculation changes earnings. A
modifier that adds a fixed amount to Child Benefit therefore keeps that amount
through the earnings step. For a policy that should vary with earnings, use
parameter changes or a formula reform; setting its calculated value once cannot
represent that dependence.

This input retention also applies to ordinary `set_input` calls on an
already-built simulation, including calls outside any modifier or scenario.
`reset_calculations` retains every surviving explicit input visible to that
simulation, including inputs absent at construction, and all three marginal-rate
calculations retain them too. To undo an override, call
`simulation.delete_arrays(variable, period)`, then reset or recalculate so the
variable's formula or default runs again. A reset alone no longer undoes an
input supplied after construction.

`UKSingleYearDataset.from_simulation(simulation, year)` exports the inputs set
for that year after the build, in columns after the ones the simulation was
built with. An input that was deleted again, or that belongs to a variable a
reform neutralized, adds no column.

The dataset holds one value for each input, for one year. So the results after a
reload can differ from the original simulation's in these cases:

- **An input set after the build only for an earlier year, or by month.** The
  export leaves it out and an `InputLeftOutWarning` names it. The simulation may
  carry the value into the exported year, but many formulas ask whether an input
  was set for that year itself. A trading loss set for 2025 is not a new loss for
  Class 4 in 2026, for example. If the input applies in the exported year, set it
  for that year before you export.
- **Results that build on earlier years.** Class 4 losses brought forward, PIP
  points and evidence of earlier study read earlier years' inputs. The warning
  names those set after the build, even if the exported year has its own.
- **Rules that read the data year.** A simulation built from the export takes the
  exported year as its data year. The model reads the State Pension report for
  the data year. So a report set for a later year does not change the original
  simulation's pension, but a dataset exported for that year uses it.
- **Totals that the build moves.** The build treats `employment_income`,
  `capital_gains`, `employee_pension_contributions` and `bus_fare_spending` as
  amounts before the model's adjustments. A total set after the build is final in
  the original simulation, but a reload adjusts it, as it would a total supplied
  at the build. From 2029, when the salary sacrifice cap starts, this lowers
  employment income slightly.
- **Later years.** A simulation built from the export projects its columns to
  later years, as it does for any dataset. A Child Benefit amount set for 2025
  alone also applies from 2026, where the original runs the formula.

`to_input_dataframe` exports each input for the period it was set for, months
included.

Every top-level `Simulation.set_input` on a built simulation queues
dependent-cache cleanup before its next outermost read. This includes simulations with no modifier: a
caller can read Child Benefit, add an amount and then obtain fresh income and
response values. Inputs stored only on another clone or branch do not become
the parent's inputs. Formula and framework writes during a calculation keep
their existing selective invalidation.

In that cleanup, as in `reset_calculations`, the simulation keeps only the
years of each input variable that the data, a modifier or a caller supplied.
It calculates the other years again, whether it grew them from an earlier
input by the variable's uprating index, carried an earlier input into them,
ran the variable's formula for them or, for a stored household total, grew
them from an earlier total. So when a caller sets an input for an earlier year
after a calculation, the later years the simulation had already filled follow
it, as they do on a named branch and in a new simulation that gets the same
inputs. The simulation keeps a later year that the data or `set_input`
supplied.

Direct edits of the parameter tree require a separate array-cache boundary.
After calling a parameter's `update` method on a built simulation, call
`simulation.drop_computed_arrays()` before reading its results. This public
method requires PolicyEngine Core 3.33.0 or later; the model's own minimum version
is later than that.
In a wrapper
that runs a policy callback, late dynamic parameter updates and a dynamic
callback, clear computed arrays after each operation in that order. This
preserves the input values and lets the next operation see the updated policy.
A wrapper must also use a country-model release containing the native input
retention fix; array cleanup alone does not add it to an older release.

Modifiers with `applied_before_data_load=True` run before the simulation has its
data. They can change parameters or model structure at that stage; modifiers
that read or set household inputs belong after data load.

### Creating a two-child limit repeal scenario

The two-child limit restricted Universal Credit child elements to the first two children until April 2026. Here's how to build a scenario that removes this restriction from 2025:

```{note}
The two-child limit is controlled by this parameter - setting it to infinity effectively removes the limit.
```

```python
import numpy as np
from policyengine_uk import Scenario

# The two-child limit is controlled by this parameter
# Setting it to infinity effectively removes the limit
repeal_two_child_limit = Scenario(
    parameter_changes={
        "gov.dwp.universal_credit.elements.child.limit.child_count": {
            "year:2025:10": np.inf  # No limit for ten years from January 2025
        }
    }
)

# Test this on a family with three children
large_family = {
    "people": {
        "parent": {"age": {2025: 35}, "employment_income": {2025: 18_000}},
        "child1": {"age": {2025: 12}},
        "child2": {"age": {2025: 8}},
        "child3": {"age": {2025: 4}},  # Third child - gets no UC child element in 2025
    },
    "benunits": {"family": {"members": ["parent", "child1", "child2", "child3"]}},
    "households": {
        "home": {
            "members": ["parent", "child1", "child2", "child3"],
            "rent": {2025: 10200},  # Annual rent
        }
    },
}

# Compare the impact
baseline_sim = Simulation(situation=large_family)
reformed_sim = Simulation(situation=large_family, scenario=repeal_two_child_limit)

baseline_uc = baseline_sim.calculate("universal_credit", 2025).mean()
reformed_uc = reformed_sim.calculate("universal_credit", 2025).mean()

increase = reformed_uc - baseline_uc
print(f"UC increase from third child: £{increase:.2f} per year")
```

### Building a benefit cap reindexing scenario

```{warning}
The benefit cap has risen only once since 2016, in April 2023.
```

Here's how to create a scenario that automatically indexes it to CPI:

```python
from policyengine_uk import Scenario, Simulation
from policyengine_core.parameters import Parameter


def reindex_benefit_cap_to_cpi(simulation: Simulation):
    """Modify simulation to index benefit cap parameters to CPI inflation"""
    # Reset the parameter system to make changes
    simulation.tax_benefit_system.reset_parameters()

    # Find all benefit cap parameters in the system
    params = (
        simulation.tax_benefit_system.parameters.gov.dwp.benefit_cap.get_descendants()
    )

    # Filter to only the actual parameter values (leaf nodes)
    cap_parameters = [param for param in params if isinstance(param, Parameter)]

    for parameter in cap_parameters:
        # Remove any values after 2025 (current frozen values)
        parameter.values_list = [
            entry for entry in parameter.values_list if entry.instant_str < "2026-01-01"
        ]

        # Set the parameter to follow CPI uprating from 2026
        parameter.metadata.update(uprating="gov.benefit_uprating_cpi")

    # Reprocess the parameters to apply changes
    simulation.tax_benefit_system.process_parameters()


# Create the scenario using a simulation modifier
reindex_benefit_cap = Scenario(simulation_modifier=reindex_benefit_cap_to_cpi)

# Test on a family that might hit the benefit cap
benefit_cap_family = {
    "people": {
        "parent1": {"age": {2026: 30}, "employment_income": {2026: 0}},
        "parent2": {"age": {2026: 28}, "employment_income": {2026: 0}},
        "child1": {"age": {2026: 6}},
        "child2": {"age": {2026: 3}},
    },
    "benunits": {"family": {"members": ["parent1", "parent2", "child1", "child2"]}},
    "households": {
        "home": {
            "members": ["parent1", "parent2", "child1", "child2"],
            "rent": {2026: 14400},  # High annual rent
        }
    },
}

baseline_sim = Simulation(situation=benefit_cap_family)
reformed_sim = Simulation(situation=benefit_cap_family, scenario=reindex_benefit_cap)

# Compare the benefit cap levels
baseline_cap = baseline_sim.calculate("uc_benefit_cap", 2026).mean()
reformed_cap = reformed_sim.calculate("uc_benefit_cap", 2026).mean()

print(
    f"Benefit cap - frozen: £{baseline_cap:.0f}/year, indexed: £{reformed_cap:.0f}/year"
)
```

If you want to remove the cap entirely for a poverty-analysis package, PolicyEngine
UK also exposes a reusable scenario:

```python
from policyengine_uk import Simulation
from policyengine_uk.scenarios import abolish_benefit_cap

sim = Simulation(situation=benefit_cap_family, scenario=abolish_benefit_cap)
benefit_cap_reduction = sim.calculate("benefit_cap_reduction", 2026).mean()
print(f"Benefit cap reduction after abolition: £{benefit_cap_reduction:.0f}")
```

### Removing economic assumptions

If you want to isolate policy effects from forecast-driven uprating, use the
`no_economic_assumptions` scenario. It applies before data load, so it freezes
both parameter uprating and any dataset extension that depends on forecast
growth rates.

```python
from policyengine_uk import Simulation
from policyengine_uk.scenarios import no_economic_assumptions

situation = {
    "people": {"person": {"age": {2025: 40}, "employment_income": {2025: 30_000}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}

baseline = Simulation(situation=situation)
static = Simulation(situation=situation, scenario=no_economic_assumptions)

print(float(baseline.calculate("employment_income", 2026)[0]))
print(float(static.calculate("employment_income", 2026)[0]))
```

Add it to a reform to measure the reform without growth. The sum still applies the freeze before the data is built, so with a dataset (`Simulation(dataset=...)`) the projected years keep the first year's amounts too, and it applies the reform as usual:

```python
from policyengine_uk.model_api import Scenario

reform = Scenario.from_reform(
    {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2025.2099": 20_000}}
)
static_reform = Simulation(
    situation=situation, scenario=no_economic_assumptions + reform
)
```

## Advanced scenario techniques

### Time-varying parameters

Some reforms phase in over time:

```{note}
Increase the personal allowance from £13,000 in 2025 to £16,000 in 2028.
```

```python
# Increase the personal allowance from £13,000 in 2025 to £16,000 in 2028
phased_scenario = Scenario(
    parameter_changes={
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
            "2025": 13_000,
            "2026": 14_000,
            "2027": 15_000,
            "2028": 16_000,
        }
    }
)

# Test this on a middle-income earner to see the progressive impact
situation = {
    "people": {"person": {"age": {2025: 30}, "employment_income": {2025: 35_000}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}

sim = Simulation(situation=situation, scenario=phased_scenario)

# Show the allowance and the tax in each year (earnings grow too)
for year in [2025, 2026, 2027, 2028]:
    allowance = sim.calculate("personal_allowance", year).mean()
    tax = sim.calculate("income_tax", year).mean()
    print(f"{year}: Personal allowance £{allowance:.0f}, annual tax £{tax:.2f}")
```

### Dated changes

Budgets date their measures: a rate from 6 April, a freeze extended to a later tax year, a change that ends. Every way of passing a reform writes its changes onto each parameter's statutory timeline, the dated values in the YAML files. That covers `Scenario(parameter_changes=...)`, `Simulation(reform=dict)`, `Scenario.from_reform` and policyengine-core's `Reform.from_dict`. The parameters are then processed as current law is:

- uprating and the income tax and NICs threshold indexation project each parameter forward;
- each parameter is annualised to UK fiscal years by its rule: its value on 30 April, or a day-weighted average over 6 April to 5 April for `fiscal_year_blend` parameters such as the CGT rates. Parameters marked `preserve_calendar_dates` keep their dates.

So a change from 6 April 2027 sets fiscal year 2027. A change to the personal allowance after 2030-31 moves the NICs thresholds aligned with it. A change to a CPI forecast moves everything uprated from it.

```python
from policyengine_uk import Simulation

rate = "gov.hmrc.income_tax.rates.uk[0].rate"
situation = {
    "people": {"person": {"age": {2027: 40}, "employment_income": {2027: 30_000}}},
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}

# A basic rate of 21% from 6 April 2027 onwards.
from_april = Simulation(
    situation=situation, reform={rate: {"2027-04-06.2100-12-31": 0.21}}
)
# The same rate for 2027-28 only: 2028-29 is back to current law.
one_year = Simulation(
    situation=situation, reform={rate: {"2027-04-06.2028-04-05": 0.21}}
)
```

Outside a change's dates, prior law stays in force. Where the timeline states later values, they apply on their dates. Where it states none, prior law depends on how the parameter's future is made:

- the personal allowance and the basic rate limit are indexed from the previous tax year's amount (Income Tax Act 2007 ss21 and 57), so after a change ends indexation resumes from the changed amount. Freezing the allowance at £12,570 to 2033-34 gives £12,570 plus 2034-35's September CPI rise, rounded up to £10, for 2034-35, as the Finance Act 2021 freeze does for 2031-32. The National Insurance thresholds the model aligns with them follow: they align with the resumed path, and after a change to one of them alone they are aligned again;
- an amount uprated from an index, such as a benefit rate, returns to its uprated path: a one-year change to the UC standard allowance gives the uprated amount the next year. Whether a freeze of such an amount should instead resume from the frozen amount, as the 2016-2020 benefit freeze did, is an open question (policyengine-uk#2430).

A change "from a date onwards" is held flat to the end of 2100 and is not uprated or indexed. That is the key's literal reading, not something statute requires; to let indexation resume after a change, give its last tax year.

Each way of passing a reform reads period keys as it always has:

| Key | `reform=` dict | `parameter_changes` | `Reform.from_dict` |
|---|---|---|---|
| `"2027-04-06.2028-04-05"` | those dates | those dates | those dates |
| `"2027"` or `2027` | fiscal year 2027 only (calendar year 2027 on a calendar-year series) | fiscal year 2027 only (calendar year 2027 on a calendar-year series) | from 1 January 2027 onwards |
| `"2027-04-06"` | that one day of the annualised value | that one day | from that day onwards |
| a value with no period | from 1 January 2023 onwards | 2000 to 2099 | 2000 to 2099 |

A single-date key in a `reform=` dict overrides the annualised value on that day only. Formulas read annual values on 1 January, so `"2027-01-01"` sets fiscal year 2027 and `"2027-04-06"` changes nothing. On a calendar-year series (below), a 1 January key names that calendar year instead. For a `reform=` dict, the model gives a `ReformPeriodWarning` when a key can change nothing. Use `"start.stop"` keys for dated measures.

Some parameters hold one value per calendar year, dated 1 January, and are read there: the growth rates under `gov.economic_assumptions.yoy_growth`, the indices built from them under `gov.economic_assumptions.indices`, and the `household` parameters, which are not annualised. On these a bare year, or its 1 January, names the calendar year. So `{"gov.economic_assumptions.yoy_growth.obr.average_earnings": {"2027": 0.05}}` sets earnings growth in 2027: the 2027 earnings index, the May to July 2027 earnings input and the April 2028 triple lock all follow it.

Processing also builds some parameters from others: the triple lock rate (`gov.economic_assumptions.yoy_growth.triple_lock`), the lagged and private pension series, the September CPI uprating rate and the indices. A change to one is written as soon as it is built, so everything built from it follows. `{"gov.economic_assumptions.yoy_growth.triple_lock": {"2028": 0.05}}` uprates the State Pension by 5% in April 2028, exactly as `gov.dwp.state_pension.triple_lock.outturn` set for that April does. A change to an index uprates whatever is uprated by it. The deprecated `gov.simulation.labor_supply_responses` paths change the `labour_supply_responses` parameters they copy.

A dataset's later years are projected from its first by the economic assumptions as the simulation is built. Dated changes that change what that projection reads (a growth rate, say, through `parameter_changes`, `"start.stop"` or bare-year keys, or a 1 January key on a calendar-year series) are written before the data is built, so incomes, rents and council tax follow them, as with `applied_before_data_load=True`. Other dated changes come just after the data is built, before the steps that read parameters while the simulation is built: the Universal Credit rebalancing, which stores who is a new claimant, and the structural reforms that parameters switch on. Other single-day keys and a scenario's own simulation modifier run after those steps, as they always have, and leave the data as built. Datasets loaded from `hf://` or `gs://` are cached once projected, under current law only: a simulation whose projection inputs differ builds its own, so a scenario never reaches its baseline or a later simulation. A sum with a part applied before data load applies all its parameter changes before the data is built (see "Combining scenarios" above).

For stored Scottish council tax bills, published Band D charges take precedence over a scenario's assumed Scottish growth rate. The model uses the council and the band in each year, including after a move. A growth reform affects the bill only when a council is unknown or a charge is missing for either year. For example, a 2025-26 growth reform leaves a known Aberdeenshire bill on its published path, while a 2027-28 reform changes its projection. Scottish freezes and growth caps apply to both local and national increases.

A temporary band proportion ends on its specified date even when the next bill uses national growth. If Glasgow's charge is zero for 2026-27 only, a stored full Band D bill of £1,611 in 2025-26 falls to zero, then rises to £1,769.55 in 2027-28. The model applies national growth to the original £1,706 charge and restores reported reductions in their previous shares. A bill stored as zero from the outset stays zero. For simulated Scottish bills before 2022-23, the proxy is the unreformed 2025-26 charge unless a scenario changes the earlier year itself.

All of this applies when the scenario or reform is passed to `Simulation(...)`. `Scenario.apply(simulation)` on a simulation that is already built edits its annualised values instead, as it always has. It does not read period keys in `parameter_changes`, which raise an error there. For a scenario from `Scenario.from_reform`, a `"2027-04-06.2028-04-05"` key overrides those dates of the fiscal-year values, so it does not set fiscal year 2027, and the model logs a warning saying so. Pass the scenario when constructing the simulation for dated measures.
The modifier returned by `Scenario.from_reform` behaves the same way on a built simulation for changes that are no longer effective, and raises if an external override key contains no 1 January annual value.

During construction, the already-written statutory changes of an original dated reform keep the constructor's reading while their parameter paths remain untouched by foreign writes or direct parameter edits. This includes a value-equal reform called by a wrapper or a deep-copied scenario. The original modifiers still apply their single-day leftovers in order. If a user modifier edits those statutory paths and then requests the same reform, that request instead overrides the built, annualised values. An external composite replays its complete requested sequence; its children cannot skip a write merely because they equal an original constructor reform. Edits before data load remain foreign when a later modifier runs after data load. This boundary concerns parameter writes, not who the Universal Credit rebalancing stores as a new claimant.

A pure statutory or pure legacy reform can be a no-op on a copy, clone or branch only when its complete write sequence matches the latest recorded writes on its paths, the other log has no writes on those paths, and its values remain current. Mixed statutory and legacy composites on a built simulation always replay in their requested order; this can append duplicate override-log entries and change the copy's original construction reading. For example, a dict with a basic-rate window `"2026-06-01.2027-03-31": 0.31` and a VAT single-day key `"2027-01-01": 0.25` gives the 2027 basic rate its unchanged 20% construction value. Replaying its modifier on a clone overrides 1 January 2027 with 31%; the original simulation stays unchanged. Relative `Reform` classes and custom modifiers still run when called on a copy; a modifier that multiplies a parameter by 1.1 applies that multiplication to the copy's current value. When changing policy parameters on a branch, request `get_branch("policy", clone_system=True)`; the default branch shares its tax-benefit system with its parent.

Dated measures on indexed thresholds also need `Simulation(scenario=...)` or `reform=...` for the statutory projection and indexation resume described above. Applying them to a baseline-built simulation overrides only its already annualised values; it does not recalculate the indexed path after the override ends. An external key that contains no 1 January annual value raises with its path and key, including `"2027-04-06"` and `"2027-04-06.2027-12-31"`.

### Creating complex scenarios with simulation modifiers

```{important}
Some policy changes require modifying individual records rather than just changing parameters.
```

Here's how to build a scenario that phases out PIP payments for some claimants over time:

```python
import numpy as np
from policyengine_uk import Scenario, Simulation


def phase_out_pip_gradually(sim: Simulation):
    """Gradually phase out PIP for a proportion of claimants between 2025-2029"""
    # Set random seed for reproducible results
    np.random.seed(42)

    # Create random assignment for each person
    pip_phase_out_seed = np.random.random(len(sim.calculate("person_id")))

    # Define the phase-out period
    start_year = 2025
    end_year = 2029

    # Apply phase-out year by year
    for year in range(start_year, end_year + 1):
        # Get a copy of current PIP payments. calculate returns the
        # simulation's cached array, so write only to a copy and store it
        # with set_input.
        current_pip = np.array(sim.calculate("pip", year))

        # Calculate how far through the phase-out we are
        phase_progress = (year - start_year) / (end_year - start_year)

        # 25% of claimants lose PIP, gradually over the period
        # In year 1, nobody loses it; by final year, 25% have lost it completely
        affected_threshold = 0.25 * phase_progress

        # Set PIP to zero for affected claimants
        current_pip[pip_phase_out_seed < affected_threshold] = 0

        # Apply the modified values back to the simulation
        sim.set_input("pip", year, current_pip)

    return sim


# Create the scenario
pip_phase_out = Scenario(simulation_modifier=phase_out_pip_gradually)

# Test on someone who receives PIP
pip_recipient = {
    "people": {
        "person": {
            "age": {2025: 45},
            "pip_dl_category": {2025: "STANDARD"},  # Standard daily living rate
            "employment_income": {2025: 8_000},
        }
    },
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"household": {"members": ["person"]}},
}

# Compare baseline and phase-out scenarios
baseline_sim = Simulation(situation=pip_recipient)
reformed_sim = Simulation(situation=pip_recipient, scenario=pip_phase_out)

# Show how PIP changes over the phase-out period
for year in [2025, 2027, 2029]:
    baseline_pip = baseline_sim.calculate("pip", year).mean()
    reformed_pip = reformed_sim.calculate("pip", year).mean()
    print(
        f"{year}: Baseline £{baseline_pip:.0f}/year, with phase-out £{reformed_pip:.0f}/year"
    )
```

One household can't show an average effect: here the random draw leaves this person's PIP unchanged in every year. Use survey data to see who is affected.

### Building Universal Credit scenarios with dynamic changes

Some scenarios need to make changes that depend on the simulation's own data. Here's how to create a UC scenario that adjusts health-element payments based on claimant characteristics:

```python
from policyengine_uk import Scenario, Microsimulation
import numpy as np


def modify_uc_for_new_claimants(sim: Microsimulation):
    """Reduce health elements for new UC claimants while preserving claimant protections"""
    # Access the parameter system to check if reforms are active
    rebalancing_params = (
        sim.tax_benefit_system.parameters.gov.dwp.universal_credit.rebalancing
    )

    # Create random assignment to simulate new vs existing claimants
    np.random.seed(42)
    uc_seed = np.random.random(len(sim.calculate("benunit_id")))

    # Proportion of claimants who are "new" each year
    # (the values of the parameter rebalancing.new_claimant_share)
    new_claimant_rates = {
        2025: 0.00,  # No change in 2025
        2026: 0.11,  # 11% are new claimants
        2027: 0.13,
        2028: 0.16,
        2029: 0.22,
    }

    # Apply changes year by year
    for year in range(2026, 2030):
        if not rebalancing_params.active(year):
            continue  # Skip if reforms aren't active this year

        # Identify new claimants
        is_new_claimant = uc_seed < new_claimant_rates[year]

        # Modify a copy of the health element for new claimants (calculate
        # returns the cached array; set_input stores the new values)
        current_health_element = np.array(sim.calculate("uc_LCWRA_element", year))
        new_health_amount = rebalancing_params.new_claimant_health_element(year) * 12

        # Set new amount for new claimants who get health element
        current_health_element[(current_health_element > 0) & is_new_claimant] = (
            new_health_amount
        )

        sim.set_input("uc_LCWRA_element", year, current_health_element)

        # The model already applies general standard allowance uplifts through
        # the allowance's uprating. Scenario modifiers only need to add
        # claimant-specific overrides such as protected health elements.


# Create the UC rebalancing scenario
uc_rebalancing = Scenario(simulation_modifier=modify_uc_for_new_claimants)

# The rebalancing parameters are active by default; this sets them explicitly
uc_rebalancing_active = (
    Scenario(parameter_changes={"gov.dwp.universal_credit.rebalancing.active": True})
    + uc_rebalancing
)

# Test on a typical UC claimant
uc_claimant = {
    "people": {
        "person": {
            "age": {2026: 35},
            "employment_income": {2026: 8_000},
            # Limited capability for work-related activity: gets the health element
            "uc_limited_capability_for_WRA": {2026: True, 2028: True},
        }
    },
    "benunits": {"benunit": {"members": ["person"]}},
    "households": {"home": {"members": ["person"], "rent": {2026: 7200}}},
}

baseline_sim = Simulation(situation=uc_claimant)
reformed_sim = Simulation(situation=uc_claimant, scenario=uc_rebalancing_active)

# Compare UC components
for year in [2026, 2028]:
    baseline_uc = baseline_sim.calculate("universal_credit", year).mean()
    reformed_uc = reformed_sim.calculate("universal_credit", year).mean()
    print(
        f"{year}: Baseline UC £{baseline_uc:.0f}/year, reformed £{reformed_uc:.0f}/year"
    )
```

One household can't show an average effect: here the random draw leaves this claimant's health element unchanged in every year. Use survey data to see who is affected.

## Analysing scenarios at population level

Use microsimulation to understand the broader impact of your scenarios:

```python
from policyengine_uk import Microsimulation

# Create a major scenario package combining tax cuts and benefit increases
major_scenario = Scenario(
    parameter_changes={
        "gov.hmrc.income_tax.rates.uk[0].rate": 0.15,  # Cut basic rate from 20% to 15%
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": 16_000,  # Set the personal allowance to £16,000
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": 600,  # Raise the UC allowance to £600/month
        "gov.dwp.universal_credit.means_test.reduction_rate": 0.45,  # Reduce taper from 55% to 45%
    }
)

# Compare baseline and reform
baseline = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5"
)
reformed = Microsimulation(
    dataset="hf://policyengine/policyengine-uk-data/enhanced_frs_2022_23.h5",
    scenario=major_scenario,
)

# Calculate the fiscal impact of this major intervention
# Tax cuts reduce revenue, benefit increases raise spending
baseline_revenue = baseline.calculate("income_tax", 2025).sum() / 1e9
reformed_revenue = reformed.calculate("income_tax", 2025).sum() / 1e9
tax_cost = baseline_revenue - reformed_revenue

baseline_uc = baseline.calculate("universal_credit", 2025).sum() / 1e9
reformed_uc = reformed.calculate("universal_credit", 2025).sum() / 1e9
uc_cost = reformed_uc - baseline_uc

total_cost = tax_cost + uc_cost

print(f"Income tax revenue loss: £{tax_cost:.1f}bn")
print(f"UC spending increase: £{uc_cost:.1f}bn")
print(f"Total fiscal cost: £{total_cost:.1f}bn")

# Calculate distributional impact
baseline_poverty = baseline.calculate("in_poverty", 2025).mean()
reformed_poverty = reformed.calculate("in_poverty", 2025).mean()
poverty_reduction = baseline_poverty - reformed_poverty

print(f"Poverty rate reduction: {poverty_reduction:.1%}")
```

## Testing scenarios step by step

When building complex scenarios, test each component separately:

```python
# Build up a complex scenario incrementally to understand each component's impact
# Starting with an empty scenario as our baseline
base_scenario = Scenario(parameter_changes={})

# Add income tax changes
with_tax_changes = base_scenario + Scenario(
    parameter_changes={
        "gov.hmrc.income_tax.rates.uk[0].rate": 0.18,
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": 14_000,
    }
)

# Add UC changes
with_uc_changes = with_tax_changes + Scenario(
    parameter_changes={
        "gov.dwp.universal_credit.standard_allowance.amount.SINGLE_OLD": 500,
        "gov.dwp.universal_credit.means_test.reduction_rate": 0.50,
    }
)

# Add child benefit changes
full_scenario = with_uc_changes + Scenario(
    parameter_changes={
        "gov.hmrc.child_benefit.amount.eldest": 28,  # Pounds a week
        "gov.hmrc.child_benefit.amount.additional": 20,
    }
)

# Test the impact of each addition
test_situation = {
    "people": {
        "parent": {"age": {2025: 30}, "employment_income": {2025: 25_000}},
        "child": {"age": {2025: 6}},
    },
    "benunits": {"family": {"members": ["parent", "child"]}},
    "households": {
        "home": {"members": ["parent", "child"], "rent": {2025: 8400}}
    },  # Annual rent
}

# Test each incremental addition to see cumulative effects
scenarios = [
    ("Baseline", base_scenario),
    ("With tax changes", with_tax_changes),
    ("With UC changes", with_uc_changes),
    ("Full package", full_scenario),
]

for name, scenario in scenarios:
    sim = Simulation(situation=test_situation, scenario=scenario)
    net_income = sim.calculate("household_net_income", 2025).mean()
    print(f"{name}: £{net_income / 12:.2f} per month")
```

## Practical tips for scenario design

```{tip}
- Start simple and build complexity gradually
- Test scenarios on multiple household types to understand different impacts
- Use meaningful parameter names and document your choices
- Combine related changes logically (tax reforms with tax reforms, benefit changes with benefit changes)
- Always check the fiscal impact of major reforms
- Consider unintended interactions between different policy areas
```
