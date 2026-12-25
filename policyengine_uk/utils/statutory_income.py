"""Net income and adjusted net income in whole pence, as the law works them out.

The model's ``net_income`` is before pension relief and before two reliefs that
Step 2 of ITA 2007 s. 23 takes off (``STEP_2_RELIEFS``). Income Tax takes them
off through ``allowances``. A rule that compares one spouse's net income with
the other's needs them taken off first.

It also needs the exact pence. The model stores amounts as 32-bit numbers, and
a sum of them can be a penny out. So each entry is turned back into pence by
itself, and the pence are added and subtracted exactly. From £131,072, two
amounts a penny apart can be stored as the same number, so each amount here is
a range: the least and the most whole pence that the stored numbers stand for.
Below that, the two are the same.
"""

import numpy as np
from policyengine_core.parameters import get_parameter

from policyengine_uk.utils.income_tax import STEP_2_RELIEFS, employee_pension_relief
from policyengine_uk.utils.income_tax_allocation import SUMS, _listed
from policyengine_uk.utils.single_precision import (
    lower_bound,
    upper_bound,
    whole_pence,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def _stands_for(held):
    """The least and the most whole pence stored as ``held``, or the nearest
    penny where it is not a whole number of pence."""
    least = np.ceil(lower_bound(held) * 100)
    most = np.floor(upper_bound(held) * 100)
    nearest = whole_pence(held)
    return np.where(least > most, (nearest, nearest), (least, most))


def _less(amount, deduction):
    # The least that can be left is the least amount less the most deduction.
    return amount - deduction[::-1]


def _parts(person, period, income_tax, name):
    """What the variable adds, what it takes off, whether nil is the least the
    result can be, and what it adds after that."""
    variable = person.simulation.tax_benefit_system.variables[name]
    if name == "net_income_before_trade_loss_relief":
        return tuple(income_tax.adjusted_net_income_components), (), False, ()
    if name == "taxable_self_employment_income":
        deductions = income_tax.bases.taxable_self_employment_income_deductions
        return ("self_employment_income",), tuple(deductions), True, ()
    if name in SUMS:
        return SUMS[name]
    return (
        _listed(person, period, variable.adds),
        _listed(person, period, variable.subtracts),
        False,
        (),
    )


def _pence(person, period, income_tax, name):
    """The variable's amount in pence, from the amounts entered.

    An amount that is entered, or that a formula works out in some other way
    than as a sum, is the pence its own stored number stands for."""
    system = person.simulation.tax_benefit_system
    if name not in system.variables:
        amount = get_parameter(system.parameters, name)(period.start)
        return np.full((2, person.count), whole_pence(amount))
    held = person(name, period)
    if is_supplied_input(person, name, period, held):
        return _stands_for(held)
    if name == "trade_loss_relief_against_general_income":
        sources = ("trading_loss", "net_income_before_trade_loss_relief")
        return _relief_pence(person, period, income_tax, held, sources)
    plus, minus, floored, after = _parts(person, period, income_tax, name)
    if not (plus or minus):
        return _stands_for(held)
    pence = {
        part: _pence(person, period, income_tax, part) for part in plus + minus + after
    }
    total = np.zeros((2, person.count))
    for part in plus:
        total = total + pence[part]
    for part in minus:
        total = _less(total, pence[part])
    if floored:
        total = np.maximum(0, total)
    for part in after:
        total = total + pence[part]
    # Rounding in the model's own sum moves it by at most a 32-bit step for
    # each part. If it is further out, a reform has replaced the formula.
    size = sum(np.abs(amount).max(axis=0) for amount in pence.values()) / 100
    room = 100 * (len(pence) + 1) * np.spacing(np.float32(size))
    held_pence = np.asarray(held, dtype=np.float64) * 100
    is_the_sum = (total[0] - room <= held_pence) & (held_pence <= total[1] + room)
    return np.where(is_the_sum, total, _stands_for(held))


def _relief_pence(person, period, income_tax, relief, sources):
    """A relief in pence: that of the first of ``sources`` it is all of."""
    relief = np.asarray(relief, dtype=np.float32)
    pence = _stands_for(relief)
    for source in reversed(sources):
        whole = relief == np.asarray(person(source, period), dtype=np.float32)
        if whole.any():
            amount = _pence(person, period, income_tax, source)
            pence = np.where(whole, amount, pence)
    return pence


def _gross_gift_pence(person, period, income_tax):
    held = person("gift_aid_grossed_up", period)
    if is_supplied_input(person, "gift_aid_grossed_up", period, held):
        return _stands_for(held)
    gift = _pence(person, period, income_tax, "gift_aid")
    return gift / (1 - income_tax.rates.uk.rates[0])


def statutory_income_pence(person, period, parameters):
    """Net income (ITA 2007 s. 23, Step 2) and adjusted net income (s. 58).

    Each is an array of two rows, the least and the most it can be, in pence.
    An entered ``net_income`` is before pension and Step 2 reliefs, as in the
    rest of the model. An entered ``adjusted_net_income`` is the amount in
    s. 58, so nothing is taken off it again."""
    income_tax = parameters(period).gov.hmrc.income_tax

    def pence(name):
        return _pence(person, period, income_tax, name)

    def is_entered(name):
        return is_supplied_input(person, name, period, person(name, period))

    gross_gift = _gross_gift_pence(person, period, income_tax)
    held_relief = person("pension_contributions_relief", period)
    if is_supplied_input(person, "pension_contributions_relief", period, held_relief):
        pension_relief = _stands_for(held_relief)
    else:
        pension_relief = _relief_pence(
            person,
            period,
            income_tax,
            held_relief,
            ("pension_contributions", "taxable_employment_income"),
        )
    employee_relief = _relief_pence(
        person,
        period,
        income_tax,
        employee_pension_relief(person, period, parameters),
        ("employee_pension_contributions", "taxable_employment_income"),
    )
    # Relief at source, which s. 58 takes off but s. 23 does not.
    at_source = np.maximum(0, _less(pension_relief, employee_relief))

    if is_entered("adjusted_net_income"):
        adjusted = pence("adjusted_net_income")
        if not is_entered("net_income"):
            return adjusted + gross_gift + at_source, adjusted
    net = _less(pence("net_income"), employee_relief)
    for relief in STEP_2_RELIEFS:
        net = _less(net, pence(relief))
    # A relief comes off only so far as there is income (s. 25(4)).
    net = np.maximum(0, net)
    if is_entered("adjusted_net_income"):
        return net, adjusted
    return net, _less(_less(net, gross_gift), at_source)
