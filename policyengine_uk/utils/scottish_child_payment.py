"""Scottish Child Payment for a year whose terms may change partway through."""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR
from policyengine_uk.model_api import WEEKS_IN_YEAR


def uc_weeks(months):
    """SSI 2020/351 regs 19(2)(d), 20(1): include a final part week.

    April to August covers 153 days (22 weeks), through September
    183 days (27 weeks). A full year keeps the model's 52 weeks.
    """
    days = np.array([0, 30, 61, 91, 122, 153, 183, 214, 244, 275, 306, 334, 365])
    return np.where(months == MONTHS_IN_YEAR, WEEKS_IN_YEAR, (days[months] + 6) // 7)


def other_qualifying_benefit(benunit, period, qb):
    receives_ctc = (benunit("child_tax_credit", period) > 0) & qb.child_tax_credit
    receives_wtc = (benunit("working_tax_credit", period) > 0) & qb.working_tax_credit
    receives_income_support = (
        benunit("income_support_for_annual_tests", period) > 0
    ) & qb.income_support
    # SSI 2020/351 reg 18(e)-(f): the individual responsible for the child
    # (through their own or their partner's Child Benefit, Pension Credit or
    # Universal Credit award, or as a kinship carer: regs 9, 11 and 12) has
    # been awarded the benefit. The model takes that individual to be the
    # claimant or partner, not another member of the benefit unit.
    receives_jsa_income = (
        benunit("claimant_or_partner_jsa_income", period) > 0
    ) & qb.jsa_income
    receives_esa_income = (
        benunit("claimant_or_partner_esa_income", period) > 0
    ) & qb.esa_income
    receives_pension_credit = (
        benunit("pension_credit", period) > 0
    ) & qb.pension_credit

    return (
        receives_ctc
        | receives_wtc
        | receives_income_support
        | receives_jsa_income
        | receives_esa_income
        | receives_pension_credit
    )


def annual_scottish_child_payment(scp, age):
    """A year's payment for a child of each ``age`` whose family qualifies.

    ``scp`` is the ``scottish_child_payment`` parameter node. The rate and age
    limit in force at the start of the year cover every week except
    ``later_terms.weeks``, which take the later terms' rate and age limit.
    """
    later = scp.later_terms
    return (WEEKS_IN_YEAR - later.weeks) * scp.amount * (
        age < scp.max_age
    ) + later.weeks * later.amount * (age < later.max_age)
