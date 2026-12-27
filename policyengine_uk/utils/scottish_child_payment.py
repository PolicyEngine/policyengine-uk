"""Scottish Child Payment for a year whose terms may change partway through."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR, where
from policyengine_uk.utils.uc_award_periods import (
    awarded_in_each_period,
    weeks_with_award,
)

# The benefits besides Universal Credit that qualify a family, by their names in
# the parameter, and the variable for each (as in is_scp_eligible).
OTHER_BENEFITS = {
    "child_tax_credit": "child_tax_credit",
    "working_tax_credit": "working_tax_credit",
    "income_support": "income_support",
    "jsa_income": "claimant_or_partner_jsa_income",
    "esa_income": "claimant_or_partner_esa_income",
    "pension_credit": "pension_credit",
}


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


def scottish_child_payment_share_of_year(person, period, parameters):
    """The share of the year's weeks in which the family qualifies.

    A week counts if the family has a qualifying benefit for a day in it (SSI
    2020/351 reg 19(2)(d)), and a nil award doesn't count (reg 15(1)(b)). It
    is all of them, except where only Universal Credit qualifies the family, for
    some months of the year.
    """
    benunit = person.simulation.populations["benunit"]
    awarded = awarded_in_each_period(benunit, period, parameters)
    if awarded is None:
        return 1
    qualifying = parameters(
        period
    ).gov.social_security_scotland.scottish_child_payment.qualifying_benefits
    other = False
    for name, variable in OTHER_BENEFITS.items():
        other = other | ((benunit(variable, period) > 0) & bool(qualifying[name]))
    all_year = other | ~np.logical_or.reduce(awarded)
    weeks = weeks_with_award(awarded, period.start.year)
    return benunit.project(where(all_year, 1, weeks / WEEKS_IN_YEAR))
