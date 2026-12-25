from policyengine_uk.model_api import *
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
    if all(np.array_equal(limit, limits[0]) for limit in limits):
        return [min_(maximum, covered)] * len(limits)
    average = sum(limits) / len(limits)
    return [
        min_(
            where(
                average > 0, maximum * limit / where(average > 0, average, 1), maximum
            ),
            covered,
        )
        for limit in limits
    ]


class uc_childcare_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit childcare element"
    documentation = (
        "The share of childcare charges that regulation 34 pays, up to the "
        "maximum amount in regulation 36. The year's charges are spread "
        "evenly, so in 2023-24, when the maximum rose on 28 June, each "
        "assessment period's share meets its own limit."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/34",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        "https://www.legislation.gov.uk/uksi/2023/593/made",
    )
    defined_for = "uc_childcare_element_claimed"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.childcare
        expenses = max_(benunit.members("childcare_expenses", period), 0)
        covered_expenses = benunit.sum(expenses) * p.coverage_rate
        max_childcare = benunit("uc_maximum_childcare_element_amount", period)
        periods = uc_childcare_element_by_assessment_period(
            benunit, period, parameters, max_childcare, covered_expenses
        )
        if all(np.array_equal(element, periods[0]) for element in periods):
            return periods[0]
        return sum(periods) / len(periods)
