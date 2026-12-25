from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.work_allowance.uc_work_allowance import (
    uc_work_allowance_by_assessment_period,
)


def uc_earned_income_by_assessment_period(benunit, period, parameters):
    """Earned income above the work allowance in each assessment period.

    The year's earnings are spread evenly. The periods share the year's
    uc_work_allowance, supplied or calculated, as their own amounts do.
    """
    earned = benunit("uc_earned_income_before_work_allowance", period)
    allowance = benunit("uc_work_allowance", period)
    months = uc_work_allowance_by_assessment_period(benunit, period, parameters)
    total = sum(months)
    return [
        max_(
            earned / MONTHS_IN_YEAR
            - where(
                total > 0,
                allowance * month / where(total > 0, total, 1),
                allowance / MONTHS_IN_YEAR,
            ),
            0,
        )
        for month in months
    ]


class uc_earned_income(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit earned income (after deductions and work allowance)"
    documentation = (
        "The claimant's earned income, or joint claimants' combined earned "
        "income, less the work allowance. Earnings of a child, a qualifying "
        "young person or anyone else in the benefit unit who is not a "
        "claimant do not count."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 22(1)(b)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        ),
        dict(
            title="Welfare Reform Act 2012 s. 8(3) and (4)",
            href="https://www.legislation.gov.uk/ukpga/2012/5/section/8",
        ),
    ]

    def formula(benunit, period, parameters):
        # Reg. 22(1)(b) deducts "the claimant's earned income (or, in the case
        # of joint claimants, their combined earned income)". Each claimant's
        # earned income is net of their own deductions (reg. 55(5), reg.
        # 57(2)), summed over the claimants
        # (uc_earned_income_before_work_allowance); the work allowance then
        # comes off the combined earned income before the taper.
        earned_income = benunit("uc_earned_income_before_work_allowance", period)
        work_allowance = benunit("uc_work_allowance", period)
        months = uc_work_allowance_by_assessment_period(benunit, period, parameters)
        if all(np.array_equal(month, months[0]) for month in months):
            return max_(0, earned_income - work_allowance)
        # The allowance rose part way through the year, so test each
        # assessment period's share of the earnings against its own.
        return sum(uc_earned_income_by_assessment_period(benunit, period, parameters))
