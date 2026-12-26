"""Scottish Child Payment for a year whose terms may change partway through."""

from policyengine_uk.model_api import WEEKS_IN_YEAR, where
from policyengine_uk.utils.uc_award_periods import (
    awarded_in_each_period,
    weeks_with_award,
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


def receives_qualifying_benefit_besides_universal_credit(benunit, period, qb):
    """Whether the family has another benefit in SSI 2020/351 reg 14. ``qb`` is
    the ``scottish_child_payment.qualifying_benefits`` parameter node.

    Reg 18(e)-(f): the individual responsible for the child (through their own
    or their partner's Child Benefit, Pension Credit or Universal Credit award,
    or as a kinship carer: regs 9, 11 and 12) has been awarded the benefit. The
    model takes that individual to be the claimant or partner, not another
    member of the benefit unit.
    """
    return (
        ((benunit("child_tax_credit", period) > 0) & qb.child_tax_credit)
        | ((benunit("working_tax_credit", period) > 0) & qb.working_tax_credit)
        | ((benunit("income_support", period) > 0) & qb.income_support)
        | ((benunit("claimant_or_partner_jsa_income", period) > 0) & qb.jsa_income)
        | ((benunit("claimant_or_partner_esa_income", period) > 0) & qb.esa_income)
        | ((benunit("pension_credit", period) > 0) & qb.pension_credit)
    )


def scottish_child_payment_share_of_year(person, period, parameters):
    """The share of the year's weeks in which the family qualifies.

    A week counts if the family has a qualifying benefit for a day in it (SSI
    2020/351 reg 19(2)(d)), and a nil award doesn't count (reg 15(1)(b)). It
    is all of them, except where only Universal Credit qualifies the family and
    its award covers some months of the year.
    """
    benunit = person.simulation.populations["benunit"]
    awarded = awarded_in_each_period(benunit, period, parameters)
    if awarded is None:
        return 1
    qb = parameters(
        period
    ).gov.social_security_scotland.scottish_child_payment.qualifying_benefits
    weeks = weeks_with_award(awarded, period.start.year)
    other = receives_qualifying_benefit_besides_universal_credit(benunit, period, qb)
    return benunit.project(where(other, 1, weeks / WEEKS_IN_YEAR))
