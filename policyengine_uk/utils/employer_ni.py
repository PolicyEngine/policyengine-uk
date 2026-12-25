import copy

import numpy as np
from policyengine_core.enums import EnumArray
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, where

# Every variable that decides a person's secondary Class 1 liability and
# threshold and their Class 1A: those the comparison reads under current law,
# and all that those are worked out from.
CHARGE_VARIABLES = (
    "age",
    "over_16",
    "ni_class_1_secondary_liable",
    "is_apprentice",
    "company_car_list_price",
    "company_car_capital_contributions",
    "company_car_private_use_payments",
    "company_car_availability",
    "company_car_fuel_type",
    "company_car_co2_emissions",
    "company_car_electric_range",
    "company_car_registered_from_6_april_2020",
    "company_car_private_fuel_provided",
    "has_company_car",
    "company_car_appropriate_percentage",
    "company_car_benefit",
    "car_fuel_benefit",
    "benefits_in_kind",
    "ni_class_1a",
)

# What an employer's secondary Class 1 is worked out from, apart from pay and
# the variables above.
CLASS_1_VARIABLES = ("ni_employer", "ni_class_1_employer", "ni_class_1_income")

# The rest of an employer's cost, which the response holds fixed.
FIXED_COST_VARIABLES = (
    "statutory_sick_pay",
    "statutory_maternity_pay",
    "statutory_paternity_pay",
    "employer_pension_contributions",
)

# The same for the salary sacrifice terms of an employer's cost.
SALARY_SACRIFICE_VARIABLES = (
    "employment_income_before_lsr",
    "pension_contributions_via_salary_sacrifice",
    "pension_contributions_via_bonus_sacrifice",
    "pension_contributions_via_salary_sacrifice_from_pay",
    "salary_sacrifice_pension_ni_excess",
    "salary_sacrifice_returned_to_income",
    "salary_sacrifice_broad_base_haircut",
)


def current_law_reader(person, period, variables):
    """Read current-law values of `variables` for this simulation's people.

    The rules are current law's and the inputs are this simulation's. The
    baseline holds the inputs it was built with, so where one has since been
    set, changed or deleted on this simulation, the values come from a branch
    of the baseline that holds this simulation's inputs. An input describes the
    household, so on its own it never makes a difference from current law.

    `variables` must include every variable that those read are worked out from.
    Returns a function of a variable and a period, as `person` is.
    """
    simulation = person.simulation
    if not simulation.compares_with_current_law:
        return person
    baseline = simulation.current_law_simulation()
    baseline_person = baseline.populations["person"]
    if baseline_person.count != person.count:
        # The simulation was rebuilt with another number of people, and its
        # baseline still holds the first ones. It can say nothing about these,
        # so the simulation's own values stand on both sides.
        return person
    inputs = {}
    differs = False
    for name in variables:
        variable = simulation.tax_benefit_system.variables.get(name)
        if variable is None:
            # The reform deletes the variable, and its inputs with it. Current
            # law still has it, with the inputs the baseline was built with.
            continue
        baseline_variable = baseline.tax_benefit_system.variables[name]
        if _is_absent(simulation, name, period):
            # The reform takes the variable away: it reads as its default, but
            # the simulation still stores what was entered, and current law
            # reads that.
            own = _entered(person, baseline_variable, period)
            held = _entered(baseline_person, baseline_variable, period)
            if not own and name not in simulation.input_variables:
                # Taken away before the data was read, so never stored here.
                continue
        elif _input_periods(person, variable, period) and _input_periods(
            person, baseline_variable, period
        ):
            # The value for the period, whatever index it has grown with.
            own = {period: _decoded(person(name, period))}
            held = {period: _decoded(baseline_person(name, period))}
        else:
            # Nothing was entered, or only for an earlier year, which one of the
            # two sets of rules carries forward and the other replaces with a
            # formula. Current law reads what was entered.
            own = _entered(person, baseline_variable, period)
            held = _entered(baseline_person, baseline_variable, period)
        inputs[name] = own
        differs |= own.keys() != held.keys() or any(
            not np.array_equal(values, held[known]) for known, values in own.items()
        )
    if not differs:
        return person.current_law

    branch_name = "employer_ni_inputs"
    while branch_name in baseline.branches or branch_name == baseline.branch_name:
        branch_name += "_"
    branch = baseline.get_branch(branch_name)
    # Only the caller holds the branch, so the next comparison starts afresh.
    # A read-only baseline doesn't list it.
    baseline.branches.pop(branch_name, None)
    branch._refresh_calculated_values()
    # Every input, also one that equals what the baseline works out: another
    # input can change that.
    for name, values in inputs.items():
        branch.delete_arrays(name)
        for known, value in values.items():
            branch.set_input(name, known, value)
    return branch.populations["person"]


def is_redefined(simulation, names, period) -> bool:
    """Whether the reform removes any of the variables or defines it anew.

    A change of parameters alone does neither, unless it abolishes one.
    """
    reformed = simulation.tax_benefit_system.variables
    current_law = simulation.current_law_system.variables
    return any(
        is_removed(simulation, name, period)
        or (
            name in reformed
            and _definition(reformed[name]) != _definition(current_law[name])
        )
        for name in names
    )


def is_removed(simulation, name, period) -> bool:
    """Whether the reform takes away a variable that its baseline has."""
    return _is_absent(simulation, name, period) and not _is_absent(
        simulation.current_law_simulation(), name, period
    )


def _is_absent(simulation, name, period) -> bool:
    """Whether the variable is deleted, neutralized or abolished."""
    system = simulation.tax_benefit_system
    variable = system.variables.get(name)
    if variable is None or variable.is_neutralized:
        return True
    # Core's own test for gov.abolitions, which a reform may supply: without the
    # node, nothing is abolished.
    try:
        return bool(system.parameters(period).gov.abolitions[name])
    except Exception:
        return False


def _definition(variable) -> tuple:
    """What a variable is worked out from. Each tax-benefit system loads the
    variables' files afresh, so formulas are compared by their code."""
    return (
        [
            (start, getattr(formula, "__code__", formula))
            for start, formula in variable.formulas.items()
        ],
        variable.adds,
        variable.subtracts,
        variable.defined_for,
    )


def before_pay_response(person, period):
    """This simulation's people before the pay response to employer NI.

    Under current law's definitions no charge or benefit in kind depends on
    pay in a circle, and this is `person`. A reform can define one that does,
    such as a benefit worth a tenth of pay. The pay response would then depend
    on itself, so it reads what decides the charges on a branch where it is
    zero.
    """
    simulation = person.simulation
    names = (*CHARGE_VARIABLES, *CLASS_1_VARIABLES, *FIXED_COST_VARIABLES)
    # A baseline can have the same new definition, so the model's own count too.
    from policyengine_uk.system import variables as own

    reform = simulation.tax_benefit_system.variables
    if not is_redefined(simulation, names, period) and not any(
        name in reform and _definition(reform[name]) != _definition(own[name])
        for name in names
    ):
        return person
    branch_name = f"{simulation.branch_name}_before_employer_ni_response"
    while branch_name in simulation.branches:
        branch_name += "_"
    branch = simulation.get_branch(branch_name)
    # Only the caller holds the branch, so a later calculation starts afresh.
    simulation.branches.pop(branch_name, None)
    # Last year's too, for a charge that depends on last year's pay.
    for year in (period, period.last_year):
        branch.set_input(
            "employer_ni_fixed_employer_cost_change", year, np.zeros(person.count)
        )
    return branch.populations["person"]


def _input_periods(population, variable, period) -> list:
    """The periods of the inputs that can give the population's value of
    `variable`: the period itself or, for a variable with no formula, an
    earlier one."""
    known = population.get_holder(variable.name).get_input_periods(
        population.simulation.branch_name
    )
    return [
        entered
        for entered in known
        if entered == period
        or (variable.is_input_variable() and entered.start <= period.start)
    ]


def _entered(population, variable, period) -> dict:
    """Those inputs, by period, also where a reform neutralized the variable."""
    # A holder reads its default for a neutralized variable. A copy that shares
    # its storage and has current law's variable reads the inputs.
    holder = copy.copy(population.get_holder(variable.name))
    holder.variable = variable
    branch_name = population.simulation.branch_name
    return {
        entered: _decoded(holder.get_array(entered, branch_name))
        for entered in _input_periods(population, variable, period)
    }


def _decoded(values) -> np.ndarray:
    """The values as an array, with an Enum's members by name."""
    if isinstance(values, EnumArray):
        return values.decode_to_str()
    return np.asarray(values)


def secondary_class_1_threshold(person, period, class_1):
    """Annual earnings above which the secondary percentage applies.

    The secondary threshold (SSCBA 1992 s.9), raised to the upper secondary
    threshold for an earner under 21 (s.9A) and to the apprentice upper
    secondary threshold for a relevant apprentice under 25 (s.9B). s.9A(1A)
    gives s.9B priority, and s.9A still zero-rates an under-21 apprentice's
    earnings above the apprentice threshold up to the under-21 one, so the
    higher threshold applies. Earnings above it bear the secondary percentage
    (s.9A(9)-(10), s.9B(7)).

    `class_1` is a Class 1 parameter node, so a variable can apply the
    baseline and the reformed schedule with the same function. For current
    law's threshold, pass a `current_law_reader` as `person` too: a reform can
    change who is an apprentice as well as the schedule.
    """
    thresholds = class_1.thresholds
    age_limits = class_1.secondary_zero_rate_age_limits
    age = person("age", period)
    under_21_threshold = where(
        age < age_limits.under_21_group,
        thresholds.upper_secondary_threshold,
        0,
    )
    relevant_apprentice = person("is_apprentice", period) & (
        age < age_limits.relevant_apprentice
    )
    apprentice_threshold = where(
        relevant_apprentice,
        thresholds.apprentice_upper_secondary_threshold,
        0,
    )
    weekly = max_(
        class_1.employer_scale.components[1].threshold,
        max_(under_21_threshold, apprentice_threshold),
    )
    # In the earnings' float32, so that where no zero rate applies the charge
    # is computed exactly as with the scalar secondary threshold.
    return np.asarray(weekly * WEEKS_IN_YEAR, dtype=np.float32)


def salary_sacrifice_cost_terms(person, period, current_law=False):
    """The salary sacrifice terms in an employer's cost and NIC earnings.

    Employment income includes salary sacrifice returned to ordinary pay and
    the broad-base haircut, so both are pay. Class 1 earnings also include the
    sacrifice above the cap (salary_sacrifice_pension_ni_excess), which bears
    employer NI but is neither cash pay nor an actual pension payment.

    With `current_law`, each term is its value under current law at this
    simulation's inputs, so a variable can take each schedule's own terms.
    Returns the pay terms and the NIC-only earnings.
    """
    read = (
        current_law_reader(person, period, SALARY_SACRIFICE_VARIABLES)
        if current_law
        else person
    )
    pay = read("salary_sacrifice_returned_to_income", period) + read(
        "salary_sacrifice_broad_base_haircut", period
    )
    return pay, read("salary_sacrifice_pension_ni_excess", period)
