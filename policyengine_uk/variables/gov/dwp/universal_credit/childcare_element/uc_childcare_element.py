from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.childcare_element.uc_maximum_childcare_element_amount import (
    uc_childcare_limit_by_assessment_period,
)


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
        limits = uc_childcare_limit_by_assessment_period(benunit, period, parameters)
        if all(np.array_equal(limit, limits[0]) for limit in limits):
            return min_(max_childcare, covered_expenses)
        # The periods share the year's maximum, supplied or calculated, as
        # their own limits do.
        total = sum(limits)
        month = covered_expenses / MONTHS_IN_YEAR
        return sum(
            min_(
                where(
                    total > 0,
                    max_childcare * limit / where(total > 0, total, 1),
                    max_childcare / MONTHS_IN_YEAR,
                ),
                month,
            )
            for limit in limits
        )
