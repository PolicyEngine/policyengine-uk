import copy

from .cps.marriage_tax_reforms import (
    create_period_aware_expanded_ma_reform,
    create_period_aware_marriage_neutral_reform,
)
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

from policyengine_uk.utils.dated_reforms import apply_legacy_overrides


# The reforms that choose their formula in each year, by the parameter that
# switches each one on, in the order they apply. The expanded Marriage
# Allowance has two switches.
PERIOD_AWARE_REFORMS = {
    "gov.contrib.cps.marriage_tax_reforms.expanded_ma.remove_income_condition": (
        create_period_aware_expanded_ma_reform
    ),
    "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax": (
        create_period_aware_marriage_neutral_reform
    ),
    "gov.contrib.conservatives.cb_hitc_household": (
        create_period_aware_household_hitc_reform
    ),
    "gov.contrib.scotland.scottish_child_payment.in_effect": (
        create_period_aware_scottish_child_payment_reform
    ),
}
SWITCHES = (
    *PERIOD_AWARE_REFORMS,
    "gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate",
)
# A variable that only the reform adds. Where it stands already, somebody has
# supplied the reform as a class (``expanded_ma_reform``).
HELPER_VARIABLES = {
    "gov.contrib.cps.marriage_tax_reforms.expanded_ma.remove_income_condition": (
        "meets_expanded_ma_conditions"
    ),
    "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax": (
        "meets_ma_neutral_tax_conditions"
    ),
}


def switched_on_reforms(parameters, period, pending=()):
    """The ``PERIOD_AWARE_REFORMS`` the parameters switch on at any date.

    ``pending`` holds the overrides a scenario has still to make to these
    parameters, such as a reform dictionary's ``"2027-01-01"`` key. They count
    as made, and ``parameters`` itself is not changed.
    """
    pending = [override for override in pending if override.path in SWITCHES]
    if pending:
        parameters = parameters.clone()
        apply_legacy_overrides(parameters, pending)
    reforms = {
        switch: create(parameters, period)
        for switch, create in PERIOD_AWARE_REFORMS.items()
    }
    return {switch: reform for switch, reform in reforms.items() if reform is not None}


def create_structural_reforms_from_parameters(parameters, period, pending=()):
    period = periods.period(period)
    period_aware = switched_on_reforms(parameters, period, pending)
    # These two set inputs as the simulation is built, from the parameters as
    # they are then.
    input_setting = (
        disable_simulated_benefits(parameters, period),
        adjust_budgets(parameters, period),
    )
    reforms = [
        *period_aware.values(),
        *(reform for reform in input_setting if reform is not None),
    ]

    class combined_reform(Reform):
        installed = frozenset(period_aware)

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


def period_aware_formula(original, replacement, active):
    """A formula that uses ``replacement`` in the years ``active`` allows, and
    ``original`` in the others. Where the two are defined for different people,
    the formula leaves out those the selected one is not defined for."""
    masked = original.defined_for != replacement.defined_for

    def selected_definition(root, period):
        return replacement if active(root, period) else original

    def formula(population, period, parameters):
        simulation = population.simulation
        value = selected_value(population, period, parameters)
        selected = selected_definition(simulation.tax_benefit_system.parameters, period)
        if not masked or selected.defined_for is None or value is None:
            return value
        included = population(selected.defined_for, period) > 0
        default = simulation.get_holder(selected.name).default_array()
        return np.where(included, value, default)

    def selected_value(population, period, parameters):
        simulation = population.simulation
        root = simulation.tax_benefit_system.parameters
        selected = selected_definition(root, period)
        if selected.is_neutralized:
            return simulation.get_holder(selected.name).default_array()
        selected_formula = selected.get_formula(period)
        if selected_formula is None:
            return simulation._run_formula(selected, population, period)
        if selected_formula.__code__.co_argcount == 2:
            return selected_formula(population, period)
        return selected_formula(population, period, parameters)

    formula._period_aware_definition = selected_definition
    formula._period_aware_parts = (original, replacement, active)
    return formula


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
        "end",
        "set_input",
        "calculate_output",
        "uprating",
    )
    for name, original in originals.items():
        replacement = trial.variables[name]
        # Each year's mask is applied inside the formula where the two differ,
        # which needs the name of a variable.
        masks = {original.defined_for, replacement.defined_for}
        maskable = len(masks) == 1 or all(
            mask is None or isinstance(mask, str) for mask in masks
        )
        if (
            original.entity.key != replacement.entity.key
            or not maskable
            or any(
                getattr(original, key, None) != getattr(replacement, key, None)
                for key in metadata
            )
        ):
            raise ValueError(f"Structural reform changes routing metadata for {name}")
    reform.apply(system)
    for name, original in originals.items():
        replacement = system.variables[name].clone()
        routed = replacement.clone()

        starts = set(original.formulas) | set(replacement.formulas)
        if any(
            variable.adds or variable.subtracts for variable in (original, replacement)
        ):
            starts.add("0001-01-01")
        if not starts:
            raise ValueError(f"Structural reform has no formula route for {name}")
        if original.defined_for != replacement.defined_for:
            routed.defined_for = None
        routed.formulas.clear()
        routed.adds = None
        routed.subtracts = None
        routed.formulas[min(starts)] = period_aware_formula(
            original, replacement, active
        )
        system.variables[name] = routed


def updates(variable, old):
    """Whether ``variable`` is ``old`` with changes, not a new definition.

    ``update_variable`` keeps a link to the variable it updates.
    ``replace_variable`` discards the old definition, formulas included, and
    keeps no link.
    """
    seen = set()
    while variable is not None and id(variable) not in seen:
        seen.add(id(variable))
        if variable is old:
            return True
        variable = variable.baseline_variable
    return False


def definition_state(variable):
    """What a variable holds now, to see later whether it was edited in place."""
    return {
        name: copy.copy(value) if isinstance(value, (dict, list, tuple)) else value
        for name, value in vars(variable).items()
    }


def as_it_was(variable, state):
    """``variable``, or a copy with its ``state`` if it was edited in place since."""
    if vars(variable) == state:
        return variable
    earlier = variable.clone()
    vars(earlier).clear()
    vars(earlier).update(
        (name, copy.copy(value) if isinstance(value, (dict, list, tuple)) else value)
        for name, value in state.items()
    )
    return earlier


def on_new_definition(variable, old, new):
    """``variable``, an update of ``old``, as the same update of ``new``.

    An update that states no formula, ``adds`` or ``subtracts`` for some or
    all dates keeps those of the variable it updates (``update_variable``).
    Those it kept from ``old`` are replaced by those of ``new``, and those it
    states itself stay. The caller leaves out a variable that replaces ``old``
    (``updates``): it has nothing from it, even with no formula of its own.
    """
    if new is old:
        return variable
    stated = {
        start: formula
        for start, formula in variable.formulas.items()
        if old.formulas.get(start) is not formula
    }
    # A modifier can also delete formulas in place. In particular, clearing
    # the last formula must leave the variable input-only even if the routed
    # definition starts on a different date.
    deleted = old.formulas.keys() - variable.formulas.keys()
    first = min(stated, default=None)
    kept = {
        start: formula
        for start, formula in new.formulas.items()
        if (first is None or start < first)
        and start not in deleted
        and (not deleted or variable.formulas)
    }
    variable = variable.clone()
    variable.formulas.clear()
    variable.formulas.update({**kept, **stated})
    for key in ("adds", "subtracts"):
        if getattr(variable, key) == getattr(old, key):
            setattr(variable, key, getattr(new, key))
    # A reform installed later finds it as an update of this one.
    variable.baseline_variable = new
    return variable


def show_replaced_sums(system):
    """Let a caller's reform read the sum a switched reform has replaced.

    A variable with a ``period_aware_formula`` holds no ``adds`` of its own. A
    reform class that extends the list would find none, where it finds one
    before the switch. The system remembers what it shows, for the branches
    that share it.
    """
    shown = {}
    for name, variable in system.variables.items():
        original = variable
        while original.adds is None and original.subtracts is None:
            parts = [
                formula._period_aware_parts
                for formula in original.formulas.values()
                if hasattr(formula, "_period_aware_parts")
            ]
            if not parts:
                break
            original = parts[0][0]
        if original is not variable and (original.adds or original.subtracts):
            shown[name] = {
                key: copy.copy(getattr(original, key)) for key in ("adds", "subtracts")
            }
            # Copies: a reform can also append to the list it reads.
            vars(variable).update(
                {key: copy.copy(value) for key, value in shown[name].items()}
            )
    system.replaced_sums_shown = {
        **vars(system).get("replaced_sums_shown", {}),
        **shown,
    }


def hide_replaced_sums(system):
    """Take back the sums shown, where the caller's reform left them alone and
    the switched formula still stands."""
    for name, sums in vars(system).pop("replaced_sums_shown", {}).items():
        variable = system.variables.get(name)
        if (
            variable is not None
            and any(
                hasattr(formula, "_period_aware_parts")
                for formula in variable.formulas.values()
            )
            and all(getattr(variable, key) == value for key, value in sums.items())
        ):
            variable.adds = variable.subtracts = None


def use_restated_sums(variables):
    """Give a sum that a later update states to the definitions it updates.

    A reform class that states ``adds`` or ``subtracts`` for a variable with a
    ``period_aware_formula`` inherits that formula, and Core runs a formula in
    place of a sum. So the sum is passed on to the original and the
    replacement: each uses it, unless it has a formula of its own.
    """

    def with_sum(definition, stated):
        definition = definition.clone()
        for key, value in stated.items():
            setattr(definition, key, value)
        return definition

    for variable in variables.values():
        stated = {
            key: getattr(variable, key)
            for key in ("adds", "subtracts")
            if getattr(variable, key) is not None
        }
        if not stated:
            continue
        routed = {
            start: formula._period_aware_parts
            for start, formula in variable.formulas.items()
            if hasattr(formula, "_period_aware_parts")
        }
        if not routed:
            continue
        for start, (original, replacement, active) in routed.items():
            variable.formulas[start] = period_aware_formula(
                with_sum(original, stated), with_sum(replacement, stated), active
            )
        variable.adds = variable.subtracts = None
