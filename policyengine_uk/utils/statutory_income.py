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

from policyengine_uk.utils.gift_aid import grossed_up_gift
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


def _step(held):
    """How far a stored number can be from the pence it stands for, in pence."""
    return 100 * np.spacing(np.abs(np.asarray(held, dtype=np.float32)))


class _Pence:
    """The amounts of one person array in one year, in pence.

    ``worked_out(name)`` gives the least and the most a variable can be, and
    its room: how far the model's own rounding can take the stored number from
    that. The rounding of each part goes into every total made of it, however
    small the total is."""

    def __init__(self, person, period, parameters):
        self.person = person
        self.period = period
        self.parameters = parameters(period)
        self.hmrc = self.parameters.gov.hmrc
        self.known = {}

    def __call__(self, name):
        return self.worked_out(name)[0]

    def held(self, name):
        return self.person(name, self.period)

    def is_entered(self, name):
        return is_supplied_input(self.person, name, self.period, self.held(name))

    def worked_out(self, name):
        if name not in self.known:
            self.known[name] = self._work_out(name)
        return self.known[name]

    def _work_out(self, name):
        system = self.person.simulation.tax_benefit_system
        if name not in system.variables:
            amount = get_parameter(system.parameters, name)(self.period.start)
            nil = np.zeros(self.person.count)
            return np.full((2, self.person.count), whole_pence(amount)), nil
        if self.is_entered(name):
            return self.stored(name)
        if name in RELIEFS:
            return self.where_near(self.held(name), *RELIEFS[name](self))
        plus, minus, floored, after = self.parts(name)
        if not (plus or minus):
            return self.stored(name)
        amounts = {part: self.worked_out(part) for part in plus + minus + after}
        total = np.zeros((2, self.person.count))
        for part in plus:
            total = total + amounts[part][0]
        for part in minus:
            total = _less(total, amounts[part][0])
        if floored:
            total = np.maximum(0, total)
        for part in after:
            total = total + amounts[part][0]
        return self.where_near(self.held(name), total, *_room(*amounts.values()))

    def stored(self, name):
        """An amount that is entered, or that a formula works out in some other
        way, is the pence its own stored number stands for."""
        held = self.held(name)
        return _stands_for(held), _step(held)

    def where_near(self, held, total, room):
        """``total`` where rounding explains how far ``held`` is from it. If it
        is further out, a reform has replaced the formula."""
        pence = np.asarray(held, dtype=np.float64) * 100
        near = (total[0] - room <= pence) & (pence <= total[1] + room)
        return (
            np.where(near, total, _stands_for(held)),
            np.where(near, room, _step(held)),
        )

    def parts(self, name):
        """What the variable adds, what it takes off, whether nil is the least
        the result can be, and what it adds after that."""
        income_tax = self.hmrc.income_tax
        if name == "net_income_before_trade_loss_relief":
            components = tuple(income_tax.adjusted_net_income_components)
            basic_income = self.parameters.gov.contrib.ubi_center.basic_income
            if basic_income.interactions.include_in_taxable_income:
                components += ("basic_income",)
            return components, (), False, ()
        if name == "taxable_self_employment_income":
            deductions = income_tax.bases.taxable_self_employment_income_deductions
            return ("self_employment_income",), tuple(deductions), True, ()
        if name in SUMS:
            return SUMS[name]
        variable = self.person.simulation.tax_benefit_system.variables[name]
        return (
            _listed(self.person, self.period, variable.adds),
            _listed(self.person, self.period, variable.subtracts),
            False,
            (),
        )

    def profits_before_losses(self):
        """Trading profits before losses brought forward, and their room."""
        profits = self.worked_out("self_employment_income")
        bases = self.hmrc.income_tax.bases
        amounts = [profits]
        total = profits[0]
        for name in bases.taxable_self_employment_income_deductions:
            if name != "loss_relief":
                amounts.append(self.worked_out(name))
                total = _less(total, amounts[-1][0])
        return np.maximum(0, total), *_room(*amounts)

    def relevant_earnings(self):
        """Relevant UK earnings (FA 2004 s. 189(2)), and their room."""
        pay = self.worked_out("taxable_employment_income")
        profits = self.profits_before_losses()
        return pay[0] + profits[0], *_room(pay, profits)

    def relievable(self, contributions, at_source=0):
        """Contributions up to relevant UK earnings (s. 190). Only relief at
        source can go above them, up to the basic amount (s. 191(7))."""
        paid = self.worked_out(contributions)
        earnings = self.relevant_earnings()
        basic_amount = whole_pence(
            self.hmrc.income_tax.reliefs.pension_contribution.basic_amount
        )
        increase = np.minimum(np.maximum(0, basic_amount - earnings[0]), at_source)
        relief = np.minimum(paid[0], earnings[0] + increase)
        return relief * self.under_age_limit(), *_room(paid, earnings)

    def under_age_limit(self):
        limit = self.hmrc.pensions.pension_contributions_relief_age_limit
        return self.person("age", self.period) < limit


def _room(*amounts):
    """How far the model's sum of ``amounts`` can be from their pence. Each is
    rounded already, and each addition can move the sum by a 32-bit step."""
    size = sum(np.abs(pence).max(axis=0) for pence, _ in amounts) / 100
    steps = 100 * (len(amounts) + 1) * np.spacing(np.float32(size))
    return (sum(room for _, room in amounts) + steps,)


def _pension_relief(pence):
    """All pension relief (``pension_contributions_relief_amount``)."""
    at_source = pence("personal_pension_contributions")
    return pence.relievable("pension_contributions", at_source)


def _net_pay_relief(pence):
    paid = pence.worked_out("employee_pension_contributions")
    pay = pence.worked_out("taxable_employment_income")
    relief = np.minimum(paid[0], pay[0]) * pence.under_age_limit()
    return relief, *_room(paid, pay)


def _trading_allowance_deduction(pence):
    """The allowance's excess over the trade's own expenses, up to its profit
    (``trading_allowance_reliefs``), where the trader takes the allowance."""
    profit = pence.worked_out("self_employment_income")
    receipts = pence.worked_out("self_employment_gross_receipts")
    capital = pence.worked_out("capital_allowances")
    allowance = whole_pence(pence.hmrc.income_tax.allowances.trading_allowance)
    expenses = np.maximum(0, _less(receipts[0], profit[0]))
    with_receipts = np.minimum(profit[0], allowance - expenses[::-1])
    without_receipts = np.where(profit[0] <= allowance, profit[0], 0)
    known = (receipts[0][0] > 0) & (receipts[0][1] >= profit[0][0])
    relief = np.where(known, with_receipts, without_receipts)
    relief = np.maximum(0, _less(relief, capital[0]))
    # A stored nil is a trader who does not take the allowance.
    takes_it = pence.held("trading_allowance_deduction") != 0
    return relief * takes_it, *_room(profit, receipts, capital)


def _relief_cap(pence):
    """The limit on Income Tax reliefs (ITA 2007 s. 24A): a share of income
    after pension relief and before losses. No rule rounds the share, so it can
    end in a fraction of a penny."""
    cap = pence.hmrc.income_tax.reliefs.cap
    income = pence.worked_out("net_income_before_trade_loss_relief")
    profits = pence.profits_before_losses()
    after_losses = pence.worked_out("taxable_self_employment_income")
    giving = pence.worked_out("payroll_giving_deduction")
    relief = _pension_relief(pence)
    total = _less(income[0] + profits[0], after_losses[0]) + giving[0]
    total = np.maximum(0, _less(total, relief[0]))
    share = np.round(cap.rate * total, 6)
    limit = np.maximum(whole_pence(cap.amount), share)
    return limit, *_room(income, profits, after_losses, giving, relief)


def _trade_loss_relief(pence):
    """The loss, up to the income there is and to the limit on reliefs."""
    loss = pence.worked_out("trading_loss")
    income = pence.worked_out("net_income_before_trade_loss_relief")
    if pence.is_entered("adjusted_total_income") or pence.is_entered(
        "total_income_charged_to_tax"
    ):
        limit = pence.stored("income_tax_relief_cap")
    else:
        limit = pence.worked_out("income_tax_relief_cap")
    claimed = loss[0] * ~pence.held("uses_trading_allowance")
    relief = np.minimum(claimed, np.minimum(limit[0], np.maximum(0, income[0])))
    return relief, *_room(loss, income, limit)


# Reliefs that are the lowest of several amounts. The model takes the lowest of
# the stored numbers, which can be a penny or two from the lowest amount.
RELIEFS = {
    "pension_contributions_relief": _pension_relief,
    "net_pay_pension_relief": _net_pay_relief,
    "trading_allowance_deduction": _trading_allowance_deduction,
    "income_tax_relief_cap": _relief_cap,
    "trade_loss_relief_against_general_income": _trade_loss_relief,
}


def _employee_relief(pence):
    """The employee's part of pension relief, as ``employee_pension_relief``
    works it out. An entered total or part limits it."""
    total = pence.worked_out("pension_contributions_relief")
    net_pay = pence.worked_out("net_pay_pension_relief")
    paid = pence.worked_out("employee_pension_contributions")
    earnings = pence.relevant_earnings()
    amounts = [total, net_pay, paid, earnings]
    relief = np.clip(net_pay[0], 0, np.maximum(0, total[0]))
    if pence.is_entered("pension_contributions_relief"):
        personal = pence.worked_out("personal_pension_contributions")
        rest = np.maximum(0, _less(total[0], np.maximum(0, personal[0])))
        relief = np.maximum(relief, np.minimum(rest, paid[0]))
        amounts.append(personal)
        if pence.is_entered("taxable_self_employment_income"):
            profit = pence.worked_out("taxable_self_employment_income")
            pay = pence.worked_out("taxable_employment_income")
            known = np.minimum(paid[0], pay[0] + profit[0]) * pence.under_age_limit()
            relief = np.maximum(relief, known)
            amounts += [profit, pay]
    relievable = pence.relievable("employee_pension_contributions")[0]
    relief = np.minimum(np.maximum(relief, relievable), np.maximum(0, total[0]))
    return relief, *_room(*amounts)


def _gross_gift_pence(pence):
    if pence.is_entered("gift_aid_grossed_up"):
        return pence("gift_aid_grossed_up")
    return grossed_up_gift(pence("gift_aid"), pence.hmrc.income_tax.rates.uk.rates[0])


def statutory_income_pence(person, period, parameters):
    """Net income (ITA 2007 s. 23, Step 2) and adjusted net income (s. 58).

    Each is an array of two rows, the least and the most it can be, in pence.
    An entered ``net_income`` is before pension and Step 2 reliefs, as in the
    rest of the model. An entered ``adjusted_net_income`` is the amount in
    s. 58, so nothing is taken off it again."""
    pence = _Pence(person, period, parameters)
    gross_gift = _gross_gift_pence(pence)
    employee_relief, _ = pence.where_near(
        employee_pension_relief(person, period, parameters), *_employee_relief(pence)
    )
    # Relief at source, which s. 58 takes off but s. 23 does not.
    pension_relief = pence("pension_contributions_relief")
    at_source = np.maximum(0, _less(pension_relief, employee_relief))

    if pence.is_entered("adjusted_net_income"):
        adjusted = pence("adjusted_net_income")
        if not pence.is_entered("net_income"):
            return adjusted + gross_gift + at_source, adjusted
    net = _less(pence("net_income"), employee_relief)
    for relief in STEP_2_RELIEFS:
        net = _less(net, pence(relief))
    # A relief comes off only so far as there is income (s. 25(4)).
    net = np.maximum(0, net)
    if pence.is_entered("adjusted_net_income"):
        return net, adjusted
    return net, _less(_less(net, gross_gift), at_source)
