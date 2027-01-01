"""Student loan interest rates, averaged over the tax year.

The rate follows the academic year, 1 September to 31 August (SI 2009/470 reg.
3), and its caps can change each month. A tax year spans two academic years, so
each rate here is the mean of the rates for the twelve months from April to
March.
"""

import numpy as np
from policyengine_core.model_api import max_, min_, where

from policyengine_uk.utils.income_tax import (
    add_with_statutory_marriage_allowance,
    net_income_from_adjusted_net_income,
)
from policyengine_uk.utils.single_precision import (
    lower_bound,
    upper_bound,
    whole_pence,
)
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
from policyengine_uk.utils.unrelated_inputs import people_not_given, told_not_supplied
from policyengine_uk.variables.gov.hmrc.income_tax.bases.savings_income.taxable_savings_interest_income import (
    taxable_savings_interest_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.bases.taxable_dividend_income import (
    taxable_dividend_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.bases.taxable_employment_income import (
    taxable_employment_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.bases.taxable_property_income import (
    taxable_property_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.net_income import net_income
from policyengine_uk.variables.gov.hmrc.income_tax.reliefs.net_income_before_trade_loss_relief import (
    net_income_before_trade_loss_relief,
)
from policyengine_uk.variables.gov.hmrc.income_tax.total_income import total_income
from policyengine_uk.variables.gov.hmrc.income_tax.total_income_charged_to_tax import (
    total_income_charged_to_tax,
)


# What each part of total income adds and takes off, none of them below nil. The
# model adds them up in 32 bits, which can lose a penny above £131,072.
SOURCES = {
    taxable_employment_income: (
        ["employment_income", "employment_benefits", "benefits_in_kind"],
        ["employment_deductions"],
    ),
    taxable_property_income: (
        ["property_income", "taxable_rent_a_room_income"],
        ["deductible_property_finance_costs", "property_allowance_deduction"],
    ),
    taxable_savings_interest_income: (
        ["savings_interest_income", "other_investment_income"],
        [],
    ),
    taxable_dividend_income: (["dividend_income"], ["deficiency_relief"]),
}


def income_parts_before_losses(person, period, parameters):
    """The parts of ``net_income_before_trade_loss_relief``, as they are stored.

    An amount entered for the total takes the place of its parts.
    """
    name = "net_income_before_trade_loss_relief"
    if redefines(person, net_income_before_trade_loss_relief, period):
        return [person(name, period)]
    missing = None
    if reads_nonderived_value(
        person.get_holder(name), period, person.simulation.branch_name
    ):
        missing = people_not_given(person.simulation, name, period)
        if missing is None:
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
    if missing is not None:
        parts = [where(missing, part, 0) for part in parts]
        parts.append(where(missing, 0, person(name, period)))
    return parts


def highest_pence(amount):
    """The most whole pence that a stored amount can stand for.

    Below £131,072 only one number of pence is stored as ``amount``. Above it there
    can be two: £132,000.23 and £132,000.24 are the same 32-bit number. An amount
    in whole pounds stands for itself.
    """
    pence = np.floor(upper_bound(amount) * 100 + 1e-6)
    return where(amount % 1 == 0, whole_pence(amount), max_(whole_pence(amount), pence))


def lowest_pence(amount):
    """The fewest whole pence that a stored amount can stand for."""
    pence = np.ceil(lower_bound(amount) * 100 - 1e-6)
    return where(amount % 1 == 0, whole_pence(amount), min_(whole_pence(amount), pence))


def separate_amounts(names, person, period):
    """The amounts that each of ``names`` adds up, down to the last sum.

    A sum is stored in 32 bits too: a company car of £70,000.16 and its fuel of
    £9,330.47 are stored together as £79,330.625. An amount entered for a sum takes
    the place of its parts, and a reform's own list or formula is followed.
    """
    variables = person.simulation.tax_benefit_system.variables
    for name in names:
        variable = variables[name]
        is_sum = (
            isinstance(variable.adds, list)
            and all(
                part in variables and variables[part].entity.key == person.entity.key
                for part in (name, *variable.adds)
            )
            and not variable.subtracts
            and variable.defined_for is None
            and not variable.is_neutralized
            and variable.get_formula(period) is None
        )
        if is_sum and not entered_total(person, name, period):
            yield from separate_amounts(variable.adds, person, period)
        else:
            yield name


def highest_sum(added, taken_off, person, period):
    """The most whole pence that ``added`` less ``taken_off`` can stand for."""
    return sum(
        highest_pence(person(name, period))
        for name in separate_amounts(added, person, period)
    ) - sum(
        lowest_pence(person(name, period))
        for name in separate_amounts(taken_off, person, period)
    )


def lowest_net_pay_relief(pay, person, period):
    """The fewest whole pence of ``net_pay_pension_relief``.

    It is the smaller of the contributions and taxable pay, each a 32-bit sum
    that can lose a penny. ``pay`` is that pay in whole pence.
    """
    relief = person("net_pay_pension_relief", period)
    contributions = "employee_pension_contributions"
    return where(
        (relief > 0) & (relief == person(contributions, period)),
        -highest_sum([], [contributions], person, period),
        where(
            (relief > 0) & (relief == person("taxable_employment_income", period)),
            pay,
            lowest_pence(relief),
        ),
    )


def entered_total(person, name, period):
    """An entered subtotal replaces the parts only in its own household."""
    return reads_nonderived_value(
        person.get_holder(name), period, person.simulation.branch_name
    ) and not told_not_supplied(person, name, period)


def is_replaced(variable, person, period):
    """Whether an amount was entered for ``variable``, or a reform redefines it."""
    return entered_total(person, variable.__name__, period) or redefines(
        person, variable, period
    )


def total_income_before_job_expenses_exceeds(limit, person, period, parameters):
    """Whether ``total_income`` before job expenses can be over ``limit``.

    Each amount counts in the pence that its stored number stands for, because a
    32-bit sum of £150,000.01 is £150,000. Where a number stands for two amounts a
    penny apart, the higher counts, and the lower of an amount taken off. An
    amount entered for a total, or a formula of a reform's own, takes the place of
    its parts. A reform's own plain sum is followed like the model's.
    """

    def highest(name):
        return highest_sum([name], [], person, period)

    expenses = highest("employment_expenses")
    if is_replaced(total_income, person, period) or is_replaced(
        total_income_charged_to_tax, person, period
    ):
        total = highest("total_income")
        return total + expenses > whole_pence(limit)

    # Mirror total_income_charged_to_tax: losses brought forward go back in, so
    # the profits before them count in place of taxable_self_employment_income.
    gov = parameters(period).gov
    deductions = [
        add_with_statutory_marriage_allowance(
            person, period, [deduction], "taxable_self_employment_income_deductions"
        )
        for deduction in gov.hmrc.income_tax.bases.taxable_self_employment_income_deductions
        if deduction != "loss_relief"
    ]
    total = max_(
        0,
        highest("self_employment_income") - sum(map(lowest_pence, deductions)),
    )
    if is_replaced(taxable_employment_income, person, period):
        pay = highest("taxable_employment_income")
    else:
        pay = max_(0, highest_sum(*SOURCES[taxable_employment_income], person, period))
    total = total - lowest_net_pay_relief(pay, person, period)
    profits = "taxable_self_employment_income"

    if is_replaced(net_income_before_trade_loss_relief, person, period):
        total = total + highest("net_income_before_trade_loss_relief")
        total = total - lowest_pence(person(profits, period))
        return total + expenses > whole_pence(limit)

    components = list(gov.hmrc.income_tax.adjusted_net_income_components)
    if profits in components:
        components.remove(profits)
    else:
        total = total - lowest_pence(person(profits, period))
    sources = {
        variable.__name__: names
        for variable, names in SOURCES.items()
        if variable.__name__ in components and not is_replaced(variable, person, period)
    }
    for component in components:
        if component in sources:
            amount = max_(0, highest_sum(*sources[component], person, period))
            if component == "taxable_property_income":
                # The linear sum cannot reproduce the separate loss floors.
                amount = where(
                    person("overseas_property_income", period) != 0,
                    highest(component),
                    amount,
                )
            total = total + amount
        elif list(separate_amounts([component], person, period)) != [component]:
            total = total + highest(component)
        else:
            total = total + highest_pence(
                add_with_statutory_marriage_allowance(
                    person, period, [component], "adjusted_net_income_components"
                )
            )
    if gov.contrib.ubi_center.basic_income.interactions.include_in_taxable_income:
        total = total + highest_pence(person("basic_income", period))
    return total + expenses > whole_pence(limit)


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
