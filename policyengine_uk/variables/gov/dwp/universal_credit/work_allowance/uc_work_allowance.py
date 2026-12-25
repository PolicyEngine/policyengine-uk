from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_assessment_periods import assessment_period_values


def uc_work_allowance_by_assessment_period(benunit, period, parameters):
    """The monthly work allowance in each of the year's assessment periods."""
    p = parameters(period).gov.dwp.universal_credit.means_test.work_allowance
    with_housing, without_housing = [
        assessment_period_values(
            benunit, period, p[name], f"means_test.work_allowance.{name}"
        )
        for name in ("with_housing", "without_housing")
    ]
    housing = benunit("uc_housing_costs_element", period) > 0
    eligible = benunit("is_uc_work_allowance_eligible", period)
    return [
        eligible * where(housing, lower, higher)
        for lower, higher in zip(with_housing, without_housing)
    ]


class uc_work_allowance(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit work allowance"
    documentation = (
        "The year's work allowance: twelve times the monthly amount in "
        "regulation 22. In 2021-22 it adds seven months at the amounts of "
        "April 2021 and five at those of 24 November 2021, which apply to "
        "assessment periods ending on or after that day."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_work_allowance_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2021/1283/made",
        "https://www.legislation.gov.uk/nisr/2021/302/made",
    )

    def formula(benunit, period, parameters):
        months = uc_work_allowance_by_assessment_period(benunit, period, parameters)
        if all(np.array_equal(month, months[0]) for month in months):
            return months[0] * MONTHS_IN_YEAR
        return sum(months)
