from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    characteristics,
    total_over_properties,
    transitional_bills,
)


class firm_transitional_relief_supplement(Variable):
    value_type = float
    entity = Firm
    label = "Transitional Relief Supplement of the firm"
    documentation = (
        "1p per £1 of rateable value in England in 2026-27 (SI 2026/81 reg "
        "16), extended to 2027-28 and 2028-29 (announced, BRIL 8/2026). It is "
        "charged on property that had a rateable value on 31 March 2026, so "
        "it is charged only where firm_rateable_value_march_2026 is above 0; "
        "at 0 the property is taken to be new since then. Capped property "
        "does not pay it: "
        "firm_transitional_relief and firm_supporting_small_business_relief "
        "take it off again."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2026/81/regulation/16",
        "https://www.gov.uk/government/publications/82026-details-of-the-budget-package-and-the-multipliers-for-20272028/82026-details-of-the-budget-package-and-the-multipliers-for-20272028",
    ]

    def formula(firm, period, parameters):
        bills = transitional_bills(firm, period, parameters)
        return total_over_properties(characteristics(firm, period), bills.supplement)
