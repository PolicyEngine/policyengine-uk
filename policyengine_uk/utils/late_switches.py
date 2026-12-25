"""Handle contributed switches changed after structural reform selection."""

from types import SimpleNamespace

from policyengine_core.model_api import Reform, Variable
from policyengine_uk.reforms.conservatives.household_based_hitc import (
    CB_HITC as household_charge,
)
from policyengine_uk.reforms.cps.marriage_tax_reforms import (
    expanded_ma_reform,
    expanded_ma_reform_rate_only,
    marriage_neutral_it_reform,
)
from policyengine_uk.utils.parameters import _paths_changed_by_core_reform
from policyengine_uk.utils.dated_reforms import (
    apply_legacy_overrides,
    read_override_reform,
)
from policyengine_uk.reforms.scotland.scottish_child_payment_reform import (
    scottish_child_payment_reform,
)

_CHARGE = "gov.contrib.conservatives.cb_hitc_household"
_BONUS = "gov.contrib.scotland.scottish_child_payment.in_effect"
_CPS = "gov.contrib.cps.marriage_tax_reforms."
_RATE = _CPS + "expanded_ma.ma_rate"
_EXPANDED = _CPS + "expanded_ma.remove_income_condition"
_NEUTRAL = _CPS + "marriage_neutral_it.neutralise_income_tax"
_SWITCHES = (
    _EXPANDED,
    _NEUTRAL,
    _CPS + "expanded_ma.max_child_age",
    _CPS + "marriage_neutral_it.max_child_age",
    _RATE,
    "gov.contrib.policyengine.disable_simulated_benefits",
)
_BUDGETS = ("gov.dhsc.spending", "gov.dfe.education_spending", "gov.dft.spending")
_BUDGET_YEARS = range(2023, 2030)  # adjust_budget only allocates these years.


def _annual_changes(parameter, default):
    """Keep annual transitions, including returns to the default."""
    years = set()
    for entry in parameter.values_list:
        year = int(entry.instant_str[:4])
        years.add(year if entry.instant_str.endswith("-01-01") else year + 1)
    previous = default
    changes = []
    for year in sorted(years):
        value = parameter(f"{year:04d}")
        if value is None:
            value = default
        if value != previous:
            changes.append((year, value))
            previous = value
    return tuple(changes)


def switch_state(simulation, *, selecting=False, parameters=None):
    """Compare construction with what the factories could select."""
    if parameters is None:
        parameters = simulation.tax_benefit_system.parameters
    year = simulation.default_input_period
    state = {}
    for path in (*_SWITCHES, _CHARGE, _BONUS):
        parameter = parameters.get_child(path)
        off = parameters.baseline.get_child(path)(year) if path == _RATE else False
        # Even an early charge needs the dated formula for its end date.
        if selecting and (path == _CHARGE or parameter(year) == off):
            state[path] = ()
        else:
            state[path] = _annual_changes(parameter, off)
    for path in _BUDGETS:
        budget = parameters.get_child(path)
        state[path] = tuple(budget(y) for y in _BUDGET_YEARS)
    return state


def _validate(simulation, before, after, reforms=()):
    variables = simulation.tax_benefit_system.variables
    expanded = (
        "meets_expanded_ma_conditions" in variables or expanded_ma_reform in reforms
    )
    for path in (*_SWITCHES, *_BUDGETS):
        value = after[path]
        if value == before[path]:
            continue
        if path == _RATE and (expanded or expanded_ma_reform_rate_only in reforms):
            continue
        # An explicit class can supply the missing formula, but cannot
        # turn it off again or change the age captured by its factory.
        if not before[path] and value:
            if path == _NEUTRAL and (
                "meets_ma_neutral_tax_conditions" in variables
                or marriage_neutral_it_reform in reforms
            ):
                continue
            if path == _EXPANDED and expanded_ma_reform in reforms:
                continue
        year = simulation.default_input_period
        warning = f" A {year} key starts a {year + 1} policy a year early."
        if path in _BUDGETS:
            year = next(
                y
                for y, old, new in zip(_BUDGET_YEARS, before[path], value)
                if old != new
            )
            warning = ""
        raise ValueError(
            f"{path} changed after structural reforms were selected. "
            f"Rebuild with Simulation(situation=..., reform={{'{path}': {{'{year}': value}}}}) "
            f"using a whole-year key.{warning}"
        )


def _parts(reform):
    if isinstance(reform, tuple):
        for part in reform:
            yield from _parts(part)
    else:
        yield reform


def validate_switches(simulation, before, reform, overrides=()):
    """Preview declarative edits in order, without running user callbacks."""
    from policyengine_uk.utils.scenario import DatedReform

    parts = tuple(_parts(reform))
    watched = set(_SWITCHES + _BUDGETS)
    parameters = simulation.tax_benefit_system.parameters
    edits = [edit for edit in overrides if edit.path in watched]
    preview = parameters.clone() if edits else None
    if edits:
        apply_legacy_overrides(preview, edits)
    for part in parts:
        if isinstance(part, DatedReform):
            if watched.isdisjoint(part.changes):
                continue
            _, edits = read_override_reform(
                part.changes, part.reading, lambda path: False
            )
        else:
            paths = (
                part if isinstance(part, dict) else _paths_changed_by_core_reform(part)
            )
            if watched.isdisjoint(paths):
                continue
            edits = None
        if preview is None:
            preview = parameters.clone()
        if edits is not None:
            apply_legacy_overrides(preview, edits)
        else:
            change = Reform.from_dict(part) if isinstance(part, dict) else part
            change.apply(
                SimpleNamespace(
                    parameters=preview, modify_parameters=lambda fn: fn(preview)
                )
            )
    if preview is not None:
        _validate(
            simulation, before, switch_state(simulation, parameters=preview), parts
        )


def check_switches(simulation, before, reforms=()):
    """Only install formulas that read their switch in the calculation year."""
    after = switch_state(simulation)
    system = simulation.tax_benefit_system
    _validate(simulation, before, after, tuple(_parts(reforms)))
    if after[_CHARGE] != before[_CHARGE]:
        dated_household_charge.apply(system)
    if after[_BONUS] != before[_BONUS]:
        scottish_child_payment_reform.apply(system)
    if after != before:
        simulation._bind_to_tax_benefit_system()
        simulation._invalidate_all_caches()


class dated_household_charge(Reform):
    def apply(self):
        from policyengine_uk.variables.gov.hmrc.income_tax.charges.child_benefit_hitc import (
            CB_HITC as individual_charge,
        )

        # An early switch selects the household formula globally. A late
        # switch must leave earlier years on the individual calculation.
        class CB_HITC(Variable):
            defined_for = "is_higher_earner"

            def formula(person, period, parameters):
                charge = (
                    household_charge
                    if parameters(period).gov.contrib.conservatives.cb_hitc_household
                    else individual_charge
                )
                return charge.formula(person, period, parameters)

        self.update_variable(CB_HITC)
