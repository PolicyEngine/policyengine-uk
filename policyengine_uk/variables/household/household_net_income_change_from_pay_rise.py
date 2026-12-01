from policyengine_uk.model_api import *
from policyengine_uk.utils.marginal_rates import increase_for_marginal_rate
from policyengine_uk.utils.measurement_branches import (
    held_behavioural_responses,
    hold_behavioural_responses,
    retained_input_variables,
)


def household_net_income_change(baseline, higher_earnings, period):
    name = "household_net_income"
    income = baseline.tax_benefit_system.get_variable(name)
    # Respect a supplied total, a neutralisation or a reform that supplies
    # its own income formula.
    if (
        income.is_neutralized
        or income.get_formula(period) is not None
        or baseline._get_recorded_input_array(name, period) is not None
        or not isinstance(income.adds, (list, tuple))
        or not isinstance(income.subtracts, (list, tuple))
    ):
        return higher_earnings.household(name, period).astype(
            np.float64
        ) - baseline.household(name, period)

    # Subtract each component before summing the changes. The float32
    # household totals can differ by a penny even when the cash is flat.
    change = np.zeros(baseline.household.count, dtype=np.float64)
    for sign, variables in ((1, income.adds), (-1, income.subtracts)):
        for variable in variables:
            before = add(baseline.household, period, [variable])
            after = add(higher_earnings.household, period, [variable])
            change += sign * (after.astype(np.float64) - before)
    return change


class household_net_income_change_from_pay_rise(Variable):
    value_type = float
    entity = Person
    label = "Change in household net income from a pay rise"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Change in household net income when this person's employment income "
        "rises by the simulated step, holding behavioural responses fixed."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.simulation
        income_changes = np.zeros(person.count, dtype=np.float64)
        simulation = person.simulation
        adult_index_values = person("adult_index", period)
        employment_income = person("employment_income", period)
        higher_earnings = increase_for_marginal_rate(
            employment_income, p.marginal_tax_rate_delta
        )
        adult_count = p.marginal_tax_rate_adults
        # The pay rise is not a reform: each branch holds the behavioural
        # responses (labour supply and realised gains) at this simulation's
        # values.
        held_responses = held_behavioural_responses(person, period)
        for adult_index in range(1, 1 + adult_count):
            name = f"adult_{adult_index}_pay_rise"
            while name in simulation.branches or name == simulation.branch_name:
                name += "_"
            alt_simulation = simulation.get_branch(name)
            try:
                mask = adult_index_values == adult_index
                retained = retained_input_variables(alt_simulation)
                for variable in simulation.tax_benefit_system.variables:
                    variable_data = simulation.tax_benefit_system.variables[variable]
                    if (
                        variable not in retained
                        and not variable_data.is_input_variable()
                    ):
                        alt_simulation.delete_arrays(variable)
                hold_behavioural_responses(alt_simulation, period, held_responses)
                alt_simulation.set_input(
                    "employment_income",
                    period,
                    where(mask, higher_earnings, employment_income),
                )
                increase = household_net_income_change(
                    simulation, alt_simulation, period
                )
                income_changes += where(mask, person.household.project(increase), 0)
            finally:
                if simulation.branches.get(name) is alt_simulation:
                    del simulation.branches[name]
        return income_changes
