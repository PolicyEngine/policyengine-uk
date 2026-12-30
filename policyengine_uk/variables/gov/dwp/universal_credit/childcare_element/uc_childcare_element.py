from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_childcare_charges import uc_childcare_charges
from policyengine_uk.utils.uc_september import APRIL_TO_AUGUST, period_total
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
        early = min_(maximum, covered[0])
        if np.array_equal(covered[0], covered[1]):
            return [early] * len(limits)
        return [early] * APRIL_TO_AUGUST + [min_(maximum, covered[1])] * (
            len(limits) - APRIL_TO_AUGUST
        )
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
        p = parameters(period).gov.dwp.universal_credit.elements.childcare
        covered_expenses = uc_childcare_charges(benunit, period) * p.coverage_rate
        max_childcare = benunit("uc_maximum_childcare_element_amount", period)
        periods = uc_childcare_element_by_assessment_period(
            benunit, period, parameters, max_childcare, covered_expenses
        )
        if all(np.array_equal(element, periods[0]) for element in periods):
            return periods[0]
        return period_total(benunit, period, np.stack(periods)) / len(periods)
