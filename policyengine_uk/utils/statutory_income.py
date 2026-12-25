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
        return _trade_loss_relief_pence(person, period, income_tax, held)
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


# The model works a relief out from sums of up to this many stored amounts.
RELIEF_PARTS = 8


def _where_near(held, worked_out, *sums):
    """``worked_out`` where the model's own rounding explains how far ``held``
    is from it, and otherwise the pence ``held`` stands for. It is further out
    where another limit applies, or a reform has replaced the formula."""
    size = sum(np.abs(amount).max(axis=0) for amount in sums) / 100
    room = 100 * RELIEF_PARTS * np.spacing(np.float32(size))
    held_pence = np.asarray(held, dtype=np.float64) * 100
    near = (worked_out[0] - room <= held_pence) & (held_pence <= worked_out[1] + room)
    return np.where(near, worked_out, _stands_for(held))


def _trade_loss_relief_pence(person, period, income_tax, held):
    """The loss, or the income there is to take it off if that is less.

    The limit on Income Tax reliefs (s. 24A) can hold it lower."""
    loss = _pence(person, period, income_tax, "trading_loss")
    loss = loss * ~person("uses_trading_allowance", period)
    income = _pence(person, period, income_tax, "net_income_before_trade_loss_relief")
    relief = np.minimum(loss, np.maximum(0, income))
    limit = _stands_for(person("income_tax_relief_cap", period))
    below_limit = relief[1] <= limit[0]
    return np.where(
        below_limit, _where_near(held, relief, loss, income), _stands_for(held)
    )


def _pension_relief_pence(person, period, hmrc, held, contributions, at_source):
    """Pension relief in pence: the contributions, up to relevant UK earnings.

    Earnings and profits are added in pence before the lower of the two is
    taken (FA 2004 s. 190), as ``pension_contributions_relief_amount`` does
    with stored amounts. A contribution within a penny or two of earnings can
    be stored closer to either than it is."""
    income_tax = hmrc.income_tax

    def pence(name):
        return _pence(person, period, income_tax, name)

    paid = pence(contributions)
    pay = pence("taxable_employment_income")
    trade = pence("self_employment_income")
    profits = trade
    for deduction in income_tax.bases.taxable_self_employment_income_deductions:
        # Losses brought forward do not reduce relevant UK earnings.
        if deduction != "loss_relief":
            profits = _less(profits, pence(deduction))
    earnings = pay + np.maximum(0, profits)
    basic_amount = whole_pence(income_tax.reliefs.pension_contribution.basic_amount)
    # Only relief at source can go above earnings (s. 191(7)).
    increase = np.minimum(np.maximum(0, basic_amount - earnings), at_source)
    limit = earnings + increase
    age_limit = hmrc.pensions.pension_contributions_relief_age_limit
    relief = np.minimum(paid, limit) * (person("age", period) < age_limit)
    return _where_near(held, relief, paid, pay, trade)


def _entered_relief_pence(person, period, income_tax, relief, sources):
    """A relief the model takes from an entered total or part of it, in pence:
    the least of the ``sources`` it is all of."""
    relief = np.asarray(relief, dtype=np.float32)
    pence = np.full((2, person.count), np.inf)
    for source in sources:
        whole = relief == np.asarray(person(source, period), dtype=np.float32)
        if whole.any():
            amount = _pence(person, period, income_tax, source)
            pence = np.where(whole, np.minimum(pence, amount), pence)
    return np.where(np.isfinite(pence), pence, _stands_for(relief))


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
    hmrc = parameters(period).gov.hmrc
    income_tax = hmrc.income_tax

    def pence(name):
        return _pence(person, period, income_tax, name)

    def is_entered(name):
        return is_supplied_input(person, name, period, person(name, period))

    gross_gift = _gross_gift_pence(person, period, income_tax)
    held_relief = person("pension_contributions_relief", period)
    held_employee_relief = employee_pension_relief(person, period, parameters)
    total_is_entered = is_entered("pension_contributions_relief")
    if total_is_entered:
        pension_relief = _stands_for(held_relief)
    else:
        at_source = pence("personal_pension_contributions")
        pension_relief = _pension_relief_pence(
            person, period, hmrc, held_relief, "pension_contributions", at_source
        )
    if total_is_entered or is_entered("net_pay_pension_relief"):
        sources = (
            "pension_contributions_relief",
            "net_pay_pension_relief",
            "employee_pension_contributions",
            "taxable_employment_income",
        )
        employee_relief = _entered_relief_pence(
            person, period, income_tax, held_employee_relief, sources
        )
    else:
        # Only relief at source has the basic amount.
        employee_relief = _pension_relief_pence(
            person,
            period,
            hmrc,
            held_employee_relief,
            "employee_pension_contributions",
            0,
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
