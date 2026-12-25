from policyengine_uk.model_api import *


class benefit_cap_share_of_year_in_operation(Variable):
    value_type = float
    entity = BenUnit
    label = "Share of the year the benefit cap is in operation"
    documentation = (
        "Share of the fiscal year in which the law applies a benefit cap where "
        "the family lives. Northern Ireland's cap started on 31 May 2016 (SR "
        "2016/55 reg. 1), so its share is 0 in 2015-16 and 310 of 365 days in "
        "2016-17 (gov.dwp.benefit_cap_in_operation_in_northern_ireland). It is "
        "1 everywhere else, including for an unknown country. The reductions "
        "for Universal Credit (uc_benefit_cap_reduction) and Housing Benefit "
        "(housing_benefit_benefit_cap_reduction) are multiplied by it, for "
        "Housing Benefit after any grace period weeks come off it."
    )
    definition_period = YEAR
    unit = "/1"
    reference = "https://www.legislation.gov.uk/nisr/2016/55/regulation/1/made"

    def formula(benunit, period, parameters):
        dwp = parameters(period).gov.dwp
        country = benunit.household("country", period)
        in_northern_ireland = country == country.possible_values.NORTHERN_IRELAND
        return where(
            in_northern_ireland, dwp.benefit_cap_in_operation_in_northern_ireland, 1
        )
