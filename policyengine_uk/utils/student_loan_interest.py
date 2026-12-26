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


def income_before_losses_in_pence(person, period, parameters, pence=None):
    """``net_income_before_trade_loss_relief`` in whole pence.

    Each component is rounded before they are added, so no penny is lost in a
    32-bit sum. An amount entered for the total takes the place of its parts.
    """
    pence = pence or (lambda name, period: whole_pence(person(name, period)))
    name = "net_income_before_trade_loss_relief"
    if reads_nonderived_value(
        person.get_holder(name), period, person.simulation.branch_name
    ) or redefines(person, net_income_before_trade_loss_relief, period):
        return pence(name, period)

    # Mirror net_income_before_trade_loss_relief without its float32 sum.
    gov = parameters(period).gov
    total = sum(
        whole_pence(
            add_with_statutory_marriage_allowance(
                person, period, [component], "adjusted_net_income_components"
            )
        )
        for component in gov.hmrc.income_tax.adjusted_net_income_components
    )
    if gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income:
        total += pence("basic_income", period)
    return total


def total_income_in_pence(person, period, parameters):
    """``total_income`` in whole pence, to compare it with HMRC's limits.

    Around £150,000 a 32-bit amount moves in steps of 1.6 pence. An amount entered
    for the total, or a formula of a reform's own, takes the place of the parts.
    """
    for variable in (total_income, total_income_charged_to_tax):
        name = variable.__name__
        if reads_nonderived_value(
            person.get_holder(name), period, person.simulation.branch_name
        ) or redefines(person, variable, period):
            return whole_pence(person("total_income", period))

    def pence(name):
        return whole_pence(person(name, period))

    # Mirror total_income_charged_to_tax: losses brought forward go back in.
    bases = parameters(period).gov.hmrc.income_tax.bases
    deductions = sum(
        whole_pence(
            add_with_statutory_marriage_allowance(
                person,
                period,
                [deduction],
                "taxable_self_employment_income_deductions",
            )
        )
        for deduction in bases.taxable_self_employment_income_deductions
        if deduction != "loss_relief"
    )
    before_carry_forward = max_(0, pence("self_employment_income") - deductions)
    return (
        income_before_losses_in_pence(person, period, parameters)
        + before_carry_forward
        - pence("taxable_self_employment_income")
        - pence("net_pay_pension_relief")
    )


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
                income_before_losses_in_pence(person, period, parameters, pence)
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
