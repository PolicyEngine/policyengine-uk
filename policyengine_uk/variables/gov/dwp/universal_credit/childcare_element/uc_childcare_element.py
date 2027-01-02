from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import STEPS, exact_amount
from policyengine_uk.utils.uc_childcare_charges import uc_childcare_charges
from policyengine_uk.utils.uc_september import (
    APRIL_TO_AUGUST,
    PERIODS,
    calendar_periods,
    period_total,
)
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element.uc_maximum_childcare_element_amount import (
    uc_childcare_limit_by_assessment_period,
)


def uc_childcare_element_by_assessment_period(
    benunit, period, parameters, maximum, covered
):
    """The element in each assessment period, as a yearly amount.

    ``maximum`` is the year's limit, supplied or calculated, and ``covered``
    the share of the year's charges that is paid. The periods share the
    maximum as their own limits do.
    """
    limits = uc_childcare_limit_by_assessment_period(benunit, period, parameters)
    charges = [covered[0]] * APRIL_TO_AUGUST + [covered[1]] * (
        len(limits) - APRIL_TO_AUGUST
    )
    if all(np.array_equal(limit, limits[0]) for limit in limits):
        return [min_(maximum, charge) for charge in charges]
    average = sum(limits) / len(limits)
    return [
        min_(
            where(
                average > 0, maximum * limit / where(average > 0, average, 1), maximum
            ),
            charge,
        )
        for charge, limit in zip(charges, limits)
    ]


def childcare_adjustment(benunit, period, parameters, disability=None):
    """Replace the mean with each month's element where periods matter."""
    # SI 2023/593 changed the maximum in June, inside the first part.
    if period.start.year != 2023:
        return None
    person = benunit.members
    months = person(PERIODS, period)
    natural = calendar_periods(person, period)
    split = benunit.any((natural == APRIL_TO_AUGUST) & (months != natural))
    reassess = split
    if disability is not None:
        reassess = split | np.any(disability != 0, axis=0)
    if not reassess.any():
        return None
    element = benunit("uc_childcare_element", period)
    if not (reassess & (element > 0)).any():
        return None
    amounts = np.stack(childcare_periods(benunit, period, parameters))
    # Leave supplied totals and families outside this reassessment alone.
    mean = period_total(benunit, period, amounts) / MONTHS_IN_YEAR
    calculated = reassess & (mean.astype(np.float32) == element)
    return where(calculated, amounts - mean, 0)


def childcare_to_round(benunit, period, parameters, element):
    """``element``, a year's amount in 64 bits wherever it is the calculated one.

    32-bit storage can put half a penny a month just below the half. A supplied
    element stays as it is."""
    exact = np.stack(childcare_periods(benunit, period, parameters, pennies=True))
    step = np.spacing(max_(benunit("uc_childcare_element", period), 1))
    return where(np.abs(exact - element) <= STEPS * step, exact, element)


def childcare_periods(benunit, period, parameters, *, pennies=False):
    """``pennies`` starts from the pennies that the stored amounts stand for."""
    p = parameters(period).gov.dwp.universal_credit.elements.childcare
    charges = uc_childcare_charges(benunit, period, reconstruct_pennies=pennies)
    covered_expenses = charges * p.coverage_rate
    max_childcare = benunit("uc_maximum_childcare_element_amount", period)
    if pennies:
        max_childcare = exact_amount(max_childcare)
    return uc_childcare_element_by_assessment_period(
        benunit, period, parameters, max_childcare, covered_expenses
    )


class uc_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit childcare element"
    documentation = (
        "Universal Credit covers childcare for children the claimants are "
        "responsible for through August after age 16. Costs entered "
        "on a claimant or partner count only with an eligible child. "
        "Regulation 34 pays a share of charges up to the "
        "maximum amount in regulation 36. The year's charges are spread "
        "evenly, so in 2023-24, when the maximum rose on 28 June, each "
        "assessment period's share meets its own limit."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/34",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/34",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        "https://www.legislation.gov.uk/uksi/2023/593/made",
    )
    defined_for = "uc_childcare_element_claimed"

    def formula(benunit, period, parameters):
        periods = childcare_periods(benunit, period, parameters)
        if all(np.array_equal(element, periods[0]) for element in periods):
            return periods[0]
        return period_total(benunit, period, np.stack(periods)) / len(periods)
