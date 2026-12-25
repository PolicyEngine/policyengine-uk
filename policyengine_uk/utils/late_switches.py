"""Handle contributed switches changed after structural reform selection."""

from policyengine_core.model_api import Reform, Variable
from policyengine_uk.reforms.conservatives.household_based_hitc import (
    CB_HITC as household_charge,
)
from policyengine_uk.reforms.scotland.scottish_child_payment_reform import (
    scottish_child_payment_reform,
)

_CHARGE = "gov.contrib.conservatives.cb_hitc_household"
_BONUS = "gov.contrib.scotland.scottish_child_payment.in_effect"
_CPS = "gov.contrib.cps.marriage_tax_reforms."
_RATE = _CPS + "expanded_ma.ma_rate"
_SWITCHES = (
    _CPS + "expanded_ma.remove_income_condition",
    _CPS + "marriage_neutral_it.neutralise_income_tax",
    _RATE,
    "gov.contrib.policyengine.disable_simulated_benefits",
)
_BUDGETS = ("gov.dhsc.spending", "gov.dfe.education_spending", "gov.dft.spending")
_BUDGET_YEARS = range(2023, 2030)  # adjust_budget only allocates these years.


def switch_state(simulation, *, selecting=False):
    """At construction record only switches the factories could see."""
    parameters = simulation.tax_benefit_system.parameters
    year = simulation.default_input_period
    state = {}
    for path in (*_SWITCHES, _CHARGE, _BONUS):
        parameter = parameters.get_child(path)
        off = parameters.baseline.get_child(path)(year) if path == _RATE else False
        if selecting:
            years = range(year, year + 5) if path == _BONUS else (year,)
            state[path] = any(parameter(y) != off for y in years)
        else:
            state[path] = any(
                item.value is not None and item.value != off
                for item in parameter.values_list
            )
    for path in _BUDGETS:
        budget = parameters.get_child(path)
        state[path] = tuple(budget(y) for y in _BUDGET_YEARS)
    return state


def check_switches(simulation, before):
    """Only install formulas that read their switch in the calculation year."""
    after = switch_state(simulation)
    system = simulation.tax_benefit_system
    # Validate the whole change before replacing either formula.
    for path, value in after.items():
        if value == before[path]:
            continue
        if path in _SWITCHES or path in _BUDGETS:
            year = simulation.default_input_period
            if path in _BUDGETS:
                year = next(
                    y
                    for y, old, new in zip(_BUDGET_YEARS, before[path], value)
                    if old != new
                )
            raise ValueError(
                f"{path} changed after structural reforms were selected. "
                f"Rebuild with Simulation(situation=..., reform={{'{path}': {{'{year}': value}}}}) "
                "using a whole-year key."
            )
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
