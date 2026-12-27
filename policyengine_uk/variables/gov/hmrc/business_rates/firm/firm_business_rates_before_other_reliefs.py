from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_business_rates_before_other_reliefs(Variable):
    value_type = float
    entity = Firm
    label = (
        "Business rates of the firm after the transitional cap and before other reliefs"
    )
    documentation = (
        "Gross rates plus the Transitional Relief Supplement, less the "
        "transitional cap in England and Scotland. Charitable, small "
        "business, empty property and the later reliefs are worked out on "
        "this bill. Welsh transitional relief comes off last, so it is not "
        "taken off here. Equal to gross rates where no earlier rateable value "
        "is given."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2026/81/regulation/12",
        "https://www.legislation.gov.uk/ssi/2025/39/regulation/11",
    ]

    def formula(firm, period, parameters):
        gross = firm("firm_gross_business_rates", period)
        supplement = firm("firm_transitional_relief_supplement", period)
        region = firm("firm_region", period)
        is_wales = region == region.possible_values.WALES
        cap = where(is_wales, 0, firm("firm_transitional_relief", period))
        return gross + supplement - cap
