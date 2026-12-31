"""Residual income for student finance in England.

Education (Student Support) Regulations 2011 Sch 4 paras 1 and 4 to 7.
"""

import numpy as np

from policyengine_uk.utils.pensions import trading_profits_before_losses
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input


def _income_is_entered(person, period):
    return supplied_input(
        person, "adjusted_net_income", period
    ) is not None or is_supplied_input(
        person, "net_income", period, person("net_income", period)
    )


def income_before_reliefs(person, period, parameters):
    """Total income at Step 1 of section 23 of the Income Tax Act 2007 (Sch 4
    para 1(1)(o)(i)).

    Trading losses, of this year and earlier ones, come off at Step 2 and
    deficiency relief at Step 6. The model takes them off sooner, so they are
    put back. An income that is entered is used as it is.
    """
    if _income_is_entered(person, period):
        return person("net_income", period)
    earlier_losses = trading_profits_before_losses(
        person, period, parameters(period).gov.hmrc
    ) - person("taxable_self_employment_income", period)
    deficiency_relief = np.minimum(
        person("deficiency_relief", period),
        np.maximum(0, person("dividend_income", period)),
    )
    return (
        person("net_income_before_trade_loss_relief", period)
        + np.maximum(0, earlier_losses)
        + np.maximum(0, deficiency_relief)
    )


def _residual(income, deductions):
    # Deductions stop at nothing. An entered income below zero stays as it is.
    return whole_pence(np.maximum(np.minimum(income, 0), income - deductions))


def students_own_income(person, period, parameters, deduct_pension):
    """The student's residual income in pence (para 4)."""
    income = income_before_reliefs(person, period, parameters)
    pay = person("maintenance_loan_student_own_pay", period)
    # Contributions under a net pay arrangement come out of the pay, which is
    # left out already.
    pension = np.maximum(
        0,
        person("pension_contributions_relief", period)
        - person("employee_pension_contributions", period),
    )
    return _residual(income - pay, np.where(deduct_pension, pension, 0))


def relatives_income(person, period, parameters, student_deduction):
    """The residual income in pence of anyone who is somebody's parent, parent's
    partner or partner (paras 5 to 7)."""
    income = income_before_reliefs(person, period, parameters)
    pay = person("employment_income_before_lsr", period)
    if is_supplied_input(
        person, "employment_income_before_lsr", period, pay
    ) and not _income_is_entered(person, period):
        # The law counts an earlier year's pay, so an entered amount counts
        # without the cut the model projects for the salary sacrifice cap.
        income = income - person("salary_sacrifice_broad_base_haircut", period)
    # Para 5(2)(c): once for a student, whether as a parent student or as the
    # holder of a statutory award.
    student = person("maintenance_loan_eligible", period)
    return _residual(
        income,
        person("pension_contributions_relief", period) + student * student_deduction,
    )


def partners_counted_income(person, period, parameters):
    """What maintenance_loan_household_income adds for a claimant's partner."""
    allowance = parameters(
        period
    ).gov.dfe.maintenance_loans.household_income.dependent_child_deduction
    claimant = person("is_claimant_or_partner", period)
    counted = claimant * relatives_income(person, period, parameters, allowance)
    return (person.benunit.sum(counted) - counted) / 100
