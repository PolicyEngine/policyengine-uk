from .cps.marriage_tax_reforms import create_period_aware_marriage_tax_reform
from .conservatives.household_based_hitc import (
    create_period_aware_household_hitc_reform,
)
from .policyengine import (
    disable_simulated_benefits,
)
from .policyengine.adjust_budgets import adjust_budgets
from .scotland.scottish_child_payment_reform import (
    create_period_aware_scottish_child_payment_reform,
)
from policyengine_core.model_api import *
from policyengine_core import periods


def create_structural_reforms_from_parameters(parameters, period):
    period = periods.period(period)
    reforms = [
        create_period_aware_marriage_tax_reform(parameters, period),
        create_period_aware_household_hitc_reform(parameters, period),
        # disable_simulated_benefits and adjust_budgets set inputs as the
        # simulation is built. The other reforms choose their formula in each
        # year.
        disable_simulated_benefits(parameters, period),
        adjust_budgets(parameters, period),
        create_period_aware_scottish_child_payment_reform(parameters, period),
    ]
    reforms = tuple(filter(lambda x: x is not None, reforms))

    class combined_reform(Reform):
        def apply(self):
            for reform in reforms:
                reform.apply(self)

    return combined_reform


def finite_parameter_activation(leaves, predicate):
    """Whether ``predicate`` holds for the parameters' values at any date.

    Checks each date on which one of them changes, from the first date they
    all have a value. Raises if one has no value at a later date.
    """
    histories = [leaf.values_list for leaf in leaves]
    if any(not history for history in histories):
        raise ValueError("Structural reform parameters require effective history")
    first_covered = max(
        min(value.instant_str for value in history) for history in histories
    )
    points = sorted({value.instant_str for history in histories for value in history})
    available = False
    for point in points:
        if point < first_covered:
            continue
        # Calling the parameter would turn the date into a datetime.date,
        # which has no year 0, where a parameter's values can start.
        values = [leaf._get_at_instant(point) for leaf in leaves]
        if any(value is None for value in values):
            raise ValueError(f"Structural reform parameter has no value at {point}")
        # Go on after the first date it holds, to check every later value.
        active_at_point = bool(predicate(values))
        available = active_at_point or available
    return available


def parameter_ever_true(parameters, path):
    return finite_parameter_activation(
        [parameters.get_child(path)], lambda values: bool(values[0])
    )


def apply_period_aware_reform(system, reform, names, active):
    """Apply ``reform`` so that each variable in ``names`` uses the reform's
    definition in the years ``active`` allows, and the original in the others.

    Raises, before it changes ``system``, if the reform replaces an existing
    variable that is not in ``names`` (it would then apply in every year), or
    changes how Core stores or masks one that is. Variables the reform adds
    exist in every year.
    """
    originals = {name: system.variables[name].clone() for name in names}
    trial = system.clone()
    existing_variables = trial.variables.copy()
    reform.apply(trial)
    unrouted = sorted(
        name
        for name, original in existing_variables.items()
        if name not in originals and trial.variables.get(name) is not original
    )
    if unrouted:
        raise ValueError(
            "Structural reform changes unrouted existing variables: "
            + ", ".join(unrouted)
        )
    metadata = (
        "value_type",
        "definition_period",
        "default_value",
        "defined_for",
        "end",
        "set_input",
        "calculate_output",
        "uprating",
    )
    for name, original in originals.items():
        replacement = trial.variables[name]
        if original.entity.key != replacement.entity.key or any(
            getattr(original, key, None) != getattr(replacement, key, None)
            for key in metadata
        ):
            raise ValueError(f"Structural reform changes routing metadata for {name}")
    reform.apply(system)
    for name, original in originals.items():
        replacement = system.variables[name].clone()
        routed = replacement.clone()

        def route(original, replacement):
            def selected_definition(root, period):
                return replacement if active(root, period) else original

            def formula(population, period, parameters):
                simulation = population.simulation
                root = simulation.tax_benefit_system.parameters
                selected = selected_definition(root, period)
                selected_formula = selected.get_formula(period)
                if selected_formula is None:
                    return simulation._run_formula(selected, population, period)
                if selected_formula.__code__.co_argcount == 2:
                    return selected_formula(population, period)
                return selected_formula(population, period, parameters)

            formula._period_aware_definition = selected_definition
            return formula

        starts = set(original.formulas) | set(replacement.formulas)
        if any(
            variable.adds or variable.subtracts for variable in (original, replacement)
        ):
            starts.add("0001-01-01")
        if not starts:
            raise ValueError(f"Structural reform has no formula route for {name}")
        routed.formulas.clear()
        routed.adds = None
        routed.subtracts = None
        routed.formulas[min(starts)] = route(original, replacement)
        system.variables[name] = routed
