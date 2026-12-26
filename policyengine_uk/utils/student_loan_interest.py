"""Student loan interest rates, averaged over the tax year.

The rate follows the academic year, 1 September to 31 August (SI 2009/470 reg.
3), and its caps can change each month. A tax year spans two academic years, so
each rate here is the mean of the rates for the twelve months from April to
March.
"""

from policyengine_core.model_api import max_, min_, where

from policyengine_uk.utils.income_tax import (
    add_with_statutory_marriage_allowance,
    net_income_from_adjusted_net_income,
)
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.student_loans import (
    interest_income_without_an_answer,
    student_loan_income,
)
from policyengine_uk.utils.supplied_inputs import (
    reads_nonderived_value,
    redefines,
    replaces_definition,
    supplied_input,
)
from policyengine_uk.variables.gov.hmrc.income_tax.net_income import net_income
from policyengine_uk.variables.gov.hmrc.income_tax.reliefs.net_income_before_trade_loss_relief import (
    net_income_before_trade_loss_relief,
)
from policyengine_uk.variables.gov.hmrc.income_tax.total_income import total_income
from policyengine_uk.variables.gov.hmrc.income_tax.total_income_charged_to_tax import (
    total_income_charged_to_tax,
)


# Amounts of 2 ** 18 pounds or more are stored in steps of over three pence, so a
# penny can be lost altogether. Below that an amount with pence keeps a fraction.
STORED_IN_PENCE_BELOW = 2**18
# More than all the parts of total income can lose in 32-bit storage, in pence.
LOST_IN_STORAGE = 25


def income_parts_before_losses(person, period, parameters):
    """The parts of ``net_income_before_trade_loss_relief``, as they are stored.

    An amount entered for the total takes the place of its parts.
    """
    name = "net_income_before_trade_loss_relief"
    if reads_nonderived_value(
        person.get_holder(name), period, person.simulation.branch_name
    ) or redefines(person, net_income_before_trade_loss_relief, period):
        return [person(name, period)]

    # Mirror net_income_before_trade_loss_relief without its float32 sum.
    gov = parameters(period).gov
    parts = [
        add_with_statutory_marriage_allowance(
            person, period, [component], "adjusted_net_income_components"
        )
        for component in gov.hmrc.income_tax.adjusted_net_income_components
    ]
    if gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income:
        parts.append(person("basic_income", period))
    return parts


def total_income_before_job_expenses_exceeds(limit, person, period, parameters):
    """Whether ``total_income`` before job expenses is over ``limit``.

    The parts are added in whole pence, because a 32-bit sum of £150,000.01 is
    £150,000. Some parts have lost a penny before that: pay of £132,000.23 and of
    £132,000.24 are stored as the same number. So where any part has pence, a
    total within a few pence of the limit counts as over it. Nobody with whole
    pounds is affected. An amount entered for the total, or a formula of a
    reform's own, takes the place of the parts.
    """
    added = [person("employment_expenses", period)]
    taken_off = []
    if any(
        reads_nonderived_value(
            person.get_holder(variable.__name__), period, person.simulation.branch_name
        )
        or redefines(person, variable, period)
        for variable in (total_income, total_income_charged_to_tax)
    ):
        added.append(person("total_income", period))
    else:
        # Mirror total_income_charged_to_tax: losses brought forward go back in.
        bases = parameters(period).gov.hmrc.income_tax.bases
        deductions = [
            add_with_statutory_marriage_allowance(
                person,
                period,
                [deduction],
                "taxable_self_employment_income_deductions",
            )
            for deduction in bases.taxable_self_employment_income_deductions
            if deduction != "loss_relief"
        ]
        profits_before_carry_forward = max_(
            0, person("self_employment_income", period) - sum(deductions)
        )
        added += income_parts_before_losses(person, period, parameters)
        added.append(profits_before_carry_forward)
        taken_off += [
            person("taxable_self_employment_income", period),
            person("net_pay_pension_relief", period),
        ]
    total = sum(map(whole_pence, added)) - sum(map(whole_pence, taken_off))
    has_pence = sum(
        (part % 1 != 0) | (abs(part) >= STORED_IN_PENCE_BELOW)
        for part in added + taken_off
    )
    return total + where(has_pence > 0, LOST_IN_STORAGE, 0) > whole_pence(limit)


def plan_2_interest_income(person, period, parameters, answered):
    """Use the repayment income rules in whole pence for interest only.

    A borrower who says whether they are in the course period (``answered``)
    gets the income that the law counts. One who doesn't say keeps the earlier
    estimate whole, its income as well as its thresholds: the right income
    beside the old thresholds would move some rates away from the law.

    Round each taxable component before summing. For a modelled component
    with fractional pence use the nearest penny of its stored value (ties
    to even). An explicitly supplied subtotal takes the place of its parts.
    """

    def pence(name, period):
        if name == "net_income" and not replaces_definition(person, net_income, period):
            ani = supplied_input(person, "adjusted_net_income", period)
            if ani is not None:
                return net_income_from_adjusted_net_income(
                    pence, period, whole_pence(ani)
                )
            return max_(
                0,
                sum(
                    map(
                        whole_pence,
                        income_parts_before_losses(person, period, parameters),
                    )
                )
                - pence("trade_loss_relief_against_general_income", period),
            )
        return whole_pence(person(name, period))

    # These amounts are in whole pence already.
    income = where(
        answered,
        student_loan_income(pence, period, parameters, pence=lambda x: x),
        interest_income_without_an_answer(pence, period, parameters, pence=lambda x: x),
    )
    return income / 100


def average_over_tax_year(monthly_rate, period):
    """The mean of ``monthly_rate(date)`` over the tax year's twelve months.

    The dates are the 6th of each month from April to March. They stay inside
    the tax year, and after the 1st, when a new rate or cap starts.
    """
    year = period.start.year
    dates = [f"{year}-{month:02d}-06" for month in range(4, 13)]
    dates += [f"{year + 1}-{month:02d}-06" for month in range(1, 4)]
    return sum(monthly_rate(date) for date in dates) / len(dates)


def standard_interest_rate(gov, date):
    """The standard interest rate on ``date`` (SI 2009/470 reg. 3).

    The rise in RPI between the two Marches before the academic year starts, or
    zero if RPI fell. ``gov`` is the parameter tree, not its values on one day.
    Before ONS publishes a March figure, RPI growth for the calendar year that
    the March falls in stands in for it.

    For a reform to rpi_to_march, specify both dates, for example
    "2027-09-01.2028-08-31". Simulation(reform=dict) treats "2027" as
    one tax year. Reform.from_dict applies it from 1 January 2027 onward.
    """
    growth = gov.hmrc.student_loans.interest_rates.rpi_to_march(date)
    if growth is None:
        year, month = int(date[:4]), int(date[5:7])
        march_year = year if month >= 9 else year - 1
        growth = gov.economic_assumptions.yoy_growth.obr.rpi(f"{march_year}-01-01")
    return max_(0, growth)


def apply_market_rate_cap(rate, gov, date):
    """``rate`` on ``date`` after the cap that follows market rates.

    SI 2009/470 reg. 20BA(2), from December 2023, caps only a rate at least 0.1
    percentage points above the cap. The earlier reg. 20B capped any higher rate.
    ``rate`` must be in 64 bits: a 32-bit rate can fall on the wrong side.
    """
    p = gov.hmrc.student_loans.interest_rates
    cap = p.market_rate_cap(date)
    # In binary 0.086 - 0.085 comes out just under 0.001. The tolerance is far
    # above that error, and far below the difference that a penny of income makes.
    excess = p.market_rate_cap_trigger(date) - 1e-12
    return where(rate - cap >= excess, min_(rate, cap), rate)
