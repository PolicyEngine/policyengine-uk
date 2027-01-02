"""Add a stored total up again from the pennies of its parts.

The model stores each amount as a 32-bit number. A total of two amounts, such
as employee and personal pension contributions, is then no longer the number
that its pennies would be stored as, and ``exact_amount`` can't recover them.
The parts still hold them, so a rule that compares with an exact limit adds the
parts instead.
"""

import numpy as np
from policyengine_core.model_api import max_, min_, where
from policyengine_core.parameters import get_parameter

from policyengine_uk.utils.gift_aid import grossed_up_gift
from policyengine_uk.utils.single_precision import STEPS, exact_amount
from policyengine_uk.utils.supplied_inputs import (
    is_supplied_input,
    reads_nonderived_value,
    redefines,
)
from policyengine_uk.utils.unrelated_inputs import told_not_supplied
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.gift_aid import (
    gift_aid_grossed_up,
)
from policyengine_uk.variables.gov.hmrc.income_tax.rent_a_room.rent_a_room_relief import (
    rent_a_room_relief,
)
from policyengine_uk.variables.gov.hmrc.income_tax.rent_a_room.taxable_rent_a_room_income import (
    taxable_rent_a_room_income,
)
from policyengine_uk.variables.household.income.property_income_after_finance_costs import (
    property_income_after_finance_costs,
)
from policyengine_uk.variables.input.state_pension import state_pension


def _property_income_after_finance_costs(part, parameters):
    profit = part("property_income")
    costs = part("property_finance_costs")
    return where(profit > 0, max_(profit - costs, 0), profit)


def _rent_a_room_relief(part, parameters):
    return min_(part("rent_a_room_receipts"), part("rent_a_room_limit"))


def _taxable_rent_a_room_income(part, parameters):
    return part("rent_a_room_receipts") - part("rent_a_room_relief")


def _gift_aid_grossed_up(part, parameters):
    basic_rate = parameters.gov.hmrc.income_tax.rates.uk.rates[0]
    return grossed_up_gift(part("gift_aid"), basic_rate)


def _state_pension(part, parameters):
    contrib = parameters.gov.contrib
    if contrib.abolish_state_pension:
        return 0
    components = (
        "basic_state_pension",
        "additional_state_pension",
        "new_state_pension",
        "state_pension_age_addition",
        "category_d_state_pension",
        "state_pension_deferral_increase",
    )
    total = sum(map(part, components))
    # The model splits a reported pension into its parts in 32 bits, so a part
    # can be a step off its penny, and so can their sum. A fraction further from
    # the penny than those steps stays.
    whole = np.round(total, 2)
    with np.errstate(invalid="ignore", under="ignore", over="ignore"):
        near = np.abs(total - whole) <= np.minimum(
            STEPS * np.spacing(np.asarray(total, dtype=np.float32)), 0.002
        )
    total = np.where(near, whole, total)
    return total * (1 + contrib.cec.state_pension_increase)


# The formulas that join amounts in 32 bits, each with the same rule here.
# A variable with ``adds`` or ``subtracts`` needs no entry.
FORMULAS = {
    variable.__name__: (variable, rule)
    for variable, rule in (
        (property_income_after_finance_costs, _property_income_after_finance_costs),
        (rent_a_room_relief, _rent_a_room_relief),
        (taxable_rent_a_room_income, _taxable_rent_a_room_income),
        (gift_aid_grossed_up, _gift_aid_grossed_up),
        (state_pension, _state_pension),
    )
}


def exact_from_parts(population, name, period):
    """``name`` in pounds in 64 bits, added up from the pennies of its parts.

    The parts are those of the simulation's own tax-benefit system, so a
    reform's list counts. The stored total stands where the model did not work
    it out from the parts: where a user, a dataset or a scenario supplied it,
    or a reform gave it another formula. It also stands where it is further
    from the parts than 32-bit storage can move it.
    """
    return _amount_and_size(population, name, period)[0]


def _amount_and_size(population, name, period):
    """The amount, and the total size of what was added up to reach it."""
    stored = population(name, period)
    amount = exact_amount(stored)
    sizes = []

    def part(of):
        part_amount, size = _amount_and_size(population, of, period)
        sizes.append(size)
        return part_amount

    rule = _rule(population, name, period, stored)
    if rule is None:
        return amount, np.abs(amount)
    parameters = population.simulation.tax_benefit_system.parameters(period)
    worked_out = rule(part, parameters)
    # Rounding inside the sum is at most a few steps of its largest number. An
    # infinite amount has no step and stays as stored. The step at zero is
    # subnormal, which numpy reports as an underflow.
    with np.errstate(invalid="ignore", under="ignore", over="ignore"):
        size = np.maximum(sum(sizes), np.abs(worked_out))
        step = np.spacing(np.asarray(size, dtype=np.float32))
        near = np.abs(worked_out - stored.astype(np.float64)) <= STEPS * step
    return np.where(near, worked_out, amount), np.where(near, size, np.abs(amount))


def _rule(population, name, period, stored):
    """How the simulation works ``name`` out from its parts, or None."""
    simulation = population.simulation
    holder = population.get_holder(name)
    # The second test finds a total that a scenario stored (set_model_value),
    # which can be a penny from its parts.
    # The storage flag covers the entire array, including households that
    # supplied no total and still need their parts added in full precision.
    if is_supplied_input(population, name, period, stored) or (
        reads_nonderived_value(holder, period, simulation.branch_name)
        and not told_not_supplied(population, name, period)
    ):
        return None
    if name in FORMULAS:
        variable, rule = FORMULAS[name]
        return None if redefines(population, variable, period) else rule
    system = simulation.tax_benefit_system
    variable = system.get_variable(name)
    if (
        variable.get_formula(period) is not None
        or variable.is_neutralized
        or variable.defined_for is not None
    ):
        return None
    plus, minus = (
        _listed(system, names, period) for names in (variable.adds, variable.subtracts)
    )
    # A sum over another entity, or one with a parameter in it, stays as stored.
    if not (plus or minus) or not all(
        _is_part(system, part, variable) for part in (*plus, *minus)
    ):
        return None
    return lambda part, parameters: sum(map(part, plus)) - sum(map(part, minus))


def _listed(system, names, period):
    """The names in ``adds`` or ``subtracts``, which can be a parameter's."""
    if isinstance(names, str):
        names = get_parameter(system.parameters, names)(period.start)
    return tuple(names or ())


def _is_part(system, name, total):
    part = system.variables.get(name)
    return (
        part is not None
        and part.entity.key == total.entity.key
        and part.value_type is float
        and part.definition_period == total.definition_period
    )
