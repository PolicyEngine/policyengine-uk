from policyengine_uk.model_api import *


class firm_green_plant_rates_exemption(Variable):
    value_type = float
    entity = Firm
    label = "Business rates the green plant exemption saves the firm (memo)"
    documentation = (
        "Memo line, in no total: the rates the firm would pay in England on "
        "the value of its exempt green plant and machinery "
        "(firm_green_plant_exempt_rateable_value) without the exemption in "
        "SI 2022/405, on days before 1 April 2035: that value times the "
        "firm's multiplier (firm_business_rates_multiplier). The value is "
        "already left out of firm_rateable_value, so the exemption is "
        "already netted in firm_business_rates. The multiplier band and "
        "reliefs the extra value would change are ignored."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2022/405/made"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.reliefs.green_plant
        value = firm("firm_green_plant_exempt_rateable_value", period)
        multiplier = firm("firm_business_rates_multiplier", period)
        in_england = firm("firm_rates_in_england", period)
        return where(p.in_effect & in_england, value * multiplier, 0)
