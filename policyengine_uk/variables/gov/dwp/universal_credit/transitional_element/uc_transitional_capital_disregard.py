from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.transitional_element._transitional_protection import (
    transitional_protection,
)


class uc_transitional_capital_disregard(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    label = "Universal Credit transitional capital disregard"
    documentation = (
        "Capital over £16,000 left out of account for a former tax credit "
        "claimant in the assessment period that starts in this month. It "
        "applies for at most twelve assessment periods with an award, and "
        "stops for good after a period with £16,000 or less or when "
        "transitional protection ends. Capital up to £16,000 still counts. "
        "The disregarded amount does not count for the capital limit or for "
        "income from capital. This separate amount leaves the annual "
        "uc_assessable_capital, is_uc_eligible and universal_credit unchanged: "
        "the twelve periods rarely match a model year, and an annual test "
        "cannot admit a family for part of one. A year's value is its last "
        "month's."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/51",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/57",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/52",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/57",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/58",
    )

    def formula(benunit, period, parameters):
        _, disregarded = transitional_protection(benunit, period, parameters)
        return disregarded
