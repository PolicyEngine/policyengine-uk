"""Scottish Child Payment for a year whose terms may change partway through."""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR
from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.utils.uc_suspension import suspended_months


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


def qualifying_months(person, period, parameters):
    """Months from April for which each person's family has a qualifying benefit.

    A Universal Credit award can last for some months only (regs 19(2)(d) and
    20(1)). Every other benefit counts for the year, and so does a family that
    a caller marks as eligible without an award.
    """
    benunit = person.benunit
    scp = parameters(period).gov.social_security_scotland.scottish_child_payment
    months = benunit("num_uc_award_months", period)
    whole_year = other_qualifying_benefit(benunit, period, scp.qualifying_benefits)
    if not 0 < suspended_months(parameters, period) < MONTHS_IN_YEAR:
        whole_year = whole_year | (months == 0)
    return np.where(whole_year, MONTHS_IN_YEAR, months)


def weeks_by_terms(scp, months):
    """The weeks of an award of ``months`` from April that fall before the later
    terms, and those that fall under them."""
    weeks = uc_weeks(months)
    earlier = WEEKS_IN_YEAR - scp.later_terms.weeks
    return np.minimum(weeks, earlier), np.maximum(weeks - earlier, 0)


def annual_scottish_child_payment(scp, age, months):
    """A year's payment for a child of each ``age`` whose family qualifies for
    ``months`` from April.

    ``scp`` is the ``scottish_child_payment`` parameter node. The rate and age
    limit in force at the start of the year cover every week except
    ``later_terms.weeks``, which take the later terms' rate and age limit.
    """
    later = scp.later_terms
    earlier_weeks, later_weeks = weeks_by_terms(scp, months)
    return earlier_weeks * scp.amount * (
        age < scp.max_age
    ) + later_weeks * later.amount * (age < later.max_age)
