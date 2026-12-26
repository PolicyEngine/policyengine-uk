"""Scottish Child Payment for a year whose terms may change partway through."""

from policyengine_uk.model_api import WEEKS_IN_YEAR, np, where
from policyengine_uk.utils.uc_award_periods import (
    awarded_in_each_period,
    received_in_each_period,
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


# Benefits that somebody's Universal Credit can open or end for some months.
BY_THE_MONTH = ("income_support", "pension_credit")


def receives_qualifying_benefit_besides_universal_credit(
    benunit, period, qb, leaving_out=()
):
    """Whether the family has another benefit in SSI 2020/351 reg 14. ``qb`` is
    the ``scottish_child_payment.qualifying_benefits`` parameter node.

    Reg 18(e)-(f): the individual responsible for the child (through their own
    or their partner's Child Benefit, Pension Credit or Universal Credit award,
    or as a kinship carer: regs 9, 11 and 12) has been awarded the benefit. The
    model takes that individual to be the claimant or partner, not another
    member of the benefit unit.
    """
    variables = {
        "child_tax_credit": "child_tax_credit",
        "working_tax_credit": "working_tax_credit",
        "income_support": "income_support",
        "jsa_income": "claimant_or_partner_jsa_income",
        "esa_income": "claimant_or_partner_esa_income",
        "pension_credit": "pension_credit",
    }
    received = np.zeros(benunit.count, dtype=bool)
    for name, variable in variables.items():
        if name not in leaving_out:
            received |= (benunit(variable, period) > 0) & bool(qb[name])
    return received


def scottish_child_payment_share_of_year(person, period, parameters):
    """The share of the year's weeks in which the family qualifies.

    A week counts if the family has a qualifying benefit for a day in it (SSI
    2020/351 reg 19(2)(d)), and a nil award doesn't count (reg 15(1)(b)). It
    is all of them, except where only Universal Credit, or Income Support or
    Pension Credit that somebody's award of it opens or ends, qualifies the
    family for some months of the year.
    """
    benunit = person.simulation.populations["benunit"]
    awarded = awarded_in_each_period(benunit, period, parameters)
    if awarded is None:
        return 1
    qb = parameters(
        period
    ).gov.social_security_scotland.scottish_child_payment.qualifying_benefits
    others = received_in_each_period(
        benunit, period, parameters, [name for name in BY_THE_MONTH if qb[name]]
    )
    weeks = weeks_with_award(
        [
            (on & bool(qb.universal_credit)) | other
            for on, other in zip(awarded, others)
        ],
        period.start.year,
    )
    other = receives_qualifying_benefit_besides_universal_credit(
        benunit, period, qb, leaving_out=BY_THE_MONTH
    )
    return benunit.project(where(other, 1, weeks / WEEKS_IN_YEAR))
