"""A family's position in the year before, for a payment that turns on it.

The first of the 2023-24 Cost of Living Payments goes by an award in 2022-23.
A caller may enter both years, only the later one, or some inputs for both and
the rest for the later year alone. Core carries an input forward but never
back, so it would read an input entered for 2023-24 alone as the default in
2022-23: a pensioner of 75 would be 40.

``year_before`` fills those gaps in a branch, which leaves the simulation's own
2022-23 results alone:

- A fact entered for the later year only, such as a claim, a rent or a
  disability, held in the year before too. People were a year younger.
- Income and capital (``MEANS``) are not copied, because last year's amount
  isn't known: pay of £25,600 can end an award in 2022-23 that pay of £24,000
  did not. They stay at nil, which can only help a claim, and ``complete``
  is false for the family.
"""

from contextlib import contextmanager
from typing import NamedTuple

import numpy as np
from policyengine_core.enums import Enum, EnumArray

from policyengine_uk.data.capital_gains_projection import CGT_DATASET_INPUTS
from policyengine_uk.data.input_dataframe import IDENTIFIER_VARIABLES
from policyengine_uk.utils.dates import date_of_birth_fits
from policyengine_uk.utils.entry_gaps import entered_rows
from policyengine_uk.utils.measurement_branches import BEHAVIOURAL_RESPONSES
from policyengine_uk.utils.state_pension import SPLIT_INPUTS
from policyengine_uk.utils.stored_draws import REGISTERED_DRAW_NAMES
from policyengine_uk.utils.supplied_inputs import (
    _supplied_periods,
    _supplied_value,
    _visible_branch_names,
)

YEAR_BEFORE_BRANCH = "year_before"

# Income and capital that a means test counts, under each name they can be
# entered by.
MEANS = frozenset(
    {
        # Earnings.
        "employment_income",
        "employment_income_before_lsr",
        "self_employment_income",
        "self_employment_gross_receipts",
        "owned_company_income_share",
        "statutory_sick_pay",
        "statutory_maternity_pay",
        "statutory_paternity_pay",
        # Pensions.
        "private_pension_income",
        "pension_income",
        "state_pension",
        "state_pension_reported",
        "state_pension_reported_excluding_age_addition",
        "basic_state_pension",
        "new_state_pension",
        "additional_state_pension",
        # Savings, investments and property.
        "savings_interest_income",
        "tax_free_savings_income",
        "individual_savings_account_dividend_income",
        "dividend_income",
        "other_investment_income",
        "property_income",
        "property_rental_income",
        "property_income_after_finance_costs",
        "sublet_income",
        # Other income.
        "miscellaneous_income",
        "income_not_otherwise_charged",
        "private_transfer_income",
        "maintenance_income",
        "spousal_maintenance_income",
        "lump_sum_income",
        "part_2_capital_income",
        # Benefits that count as income.
        "bsp_reported",
        "esa_contrib",
        "esa_contrib_reported",
        "jsa_contrib",
        "jsa_contrib_reported",
        "incapacity_benefit",
        "incapacity_benefit_reported",
        "maternity_allowance",
        "maternity_allowance_reported",
        "widowed_parents_allowance",
        "widowed_parents_allowance_reported",
        "war_widows_pension_reported",
        # The income of a means test itself.
        "tax_credits_current_year_income",
        "tax_credits_applicable_income",
        "uc_earned_income",
        "uc_unearned_income",
        "pension_credit_income",
        "pension_credit_deemed_income",
        # Capital.
        "savings",
        "benunit_reported_capital",
        "cash_isa_balance",
        "stocks_and_shares_isa_balance",
        "lifetime_isa_balance",
        "gross_financial_wealth",
        "net_financial_wealth",
        "unit_and_investment_trusts",
        "directly_held_shares",
        "corporate_wealth",
        "part_2_capital_value",
        "other_residential_property_value",
        "buy_to_let_property_value",
        "non_residential_property_value",
        "other_property_value",
        "overseas_property_value",
        "owned_land",
    }
)
# One amount under two names. A simulation holds entered pay under the second,
# and a marginal rate sets the pay it is measured at under the first.
SAME_AMOUNT = {
    "employment_income": "employment_income_before_lsr",
    "employment_income_before_lsr": "employment_income",
}
# Neither facts nor means: identifiers, amounts a measurement holds for one
# year, gains, which these means tests don't count, a dataset's draws, which
# no formula may set, and its split of one year's State Pension.
NOT_READ = frozenset(
    {
        *IDENTIFIER_VARIABLES,
        *BEHAVIOURAL_RESPONSES,
        *CGT_DATASET_INPUTS,
        *REGISTERED_DRAW_NAMES,
        *SPLIT_INPUTS,
    }
)


class YearBefore(NamedTuple):
    """``family``, the benefit units in the year before, with the gaps filled.
    ``told``: whether the family or a member has an entry for that year or an
    earlier one. ``complete``: whether all the family's income and capital
    entered for the later year is entered for the year before too.
    ``entered``: the variables entered for the year before itself."""

    family: object
    told: np.ndarray
    complete: np.ndarray
    entered: frozenset


@contextmanager
def year_before(benunit, period):
    """The ``YearBefore`` for ``period``, or None where nothing is entered for
    an earlier year."""
    simulation = benunit.simulation
    if not _has_earlier_entry(simulation, period):
        yield None
        return
    told, complete, entered, inputs = _entries(benunit, period)
    if not inputs:
        yield YearBefore(benunit, told, complete, entered)
        return
    name = YEAR_BEFORE_BRANCH
    visible = simulation._get_visible_branch_names()
    while name in simulation.branches or name in visible:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        # Whatever was calculated for the year before read the gaps.
        branch.drop_computed_arrays()
        for variable, values in inputs.items():
            branch.set_input(variable, period.last_year, values)
        family = branch.populations[benunit.entity.key]
        yield YearBefore(family, told, complete, entered)
    finally:
        simulation.branches.pop(name, None)


def _has_earlier_entry(simulation, period):
    return any(
        name not in NOT_READ
        and when.unit != "eternity"
        and when.start.year < period.start.year
        for name, _, when in getattr(simulation, "_user_input_keys", None) or ()
    )


def _entries(benunit, period):
    """What ``YearBefore`` records, and the inputs that fill the gaps."""
    simulation = benunit.simulation
    previous = period.last_year
    system = simulation.tax_benefit_system
    visible = set(_visible_branch_names(simulation))
    told = np.zeros(benunit.count, dtype=bool)
    complete = np.ones(benunit.count, dtype=bool)
    entered = set()
    inputs = {}

    def of_family(entity, rows):
        """Whether any of ``rows`` belongs to each benefit unit."""
        if entity == benunit.entity.key:
            return rows
        if entity != "person":
            rows = simulation.populations[entity].project(rows)
        return benunit.any(rows)

    def given_before(population, name):
        """The rows entered for the year before, or carried into it."""
        earlier = [
            when
            for when in _supplied_periods(population, name)
            if when.start.year <= previous.start.year
        ]
        if not earlier:
            return np.zeros(population.count, dtype=bool)
        latest = max(earlier, key=lambda when: when.start)
        if str(latest) == str(previous):
            entered.add(name)
        return entered_rows(population, name, latest)

    names = {
        name
        for name, branch, _ in simulation._user_input_keys
        if branch in visible and name not in NOT_READ
    }
    for name in sorted(names):
        variable = system.get_variable(name)
        if (
            variable is None
            or variable.definition_period != "year"
            or variable.is_neutralized
        ):
            continue
        entity = variable.entity.key
        population = simulation.populations[entity]
        given = given_before(population, name)
        if entity != "household":
            told |= of_family(entity, given)
        if name in SAME_AMOUNT:
            given = given | given_before(population, SAME_AMOUNT[name])
        value = _supplied_value(population, name, period)
        if value is None:
            continue
        gap = entered_rows(population, name, period) & ~given
        if not gap.any():
            continue
        value = np.asarray(value)
        if name in MEANS:
            complete &= ~of_family(entity, gap & (value != 0))
            continue
        if name == "age":
            value = np.maximum(value - 1, 0)
        if given.any():
            value = np.where(given, np.asarray(population(name, previous)), value)
        if variable.value_type is Enum:
            value = EnumArray(value, variable.possible_values)
        inputs[name] = value

    # A date of birth that doesn't give the person's age in the year before is
    # refused (birth_instant), which would stop the later year too. A baby
    # born since then has none that does. Age alone places those births.
    people = benunit.members
    dates = inputs.get("date_of_birth")
    if dates is None and "date_of_birth" in entered:
        dates = np.asarray(people("date_of_birth", previous))
    if dates is not None:
        ages = inputs.get("age")
        if ages is None:
            ages = people("age", previous)
        fits = date_of_birth_fits(dates, ages, previous.start.year)
        if "date_of_birth" in inputs or not fits.all():
            inputs["date_of_birth"] = np.where(fits, dates, 0)

    return told, complete, frozenset(entered), inputs
