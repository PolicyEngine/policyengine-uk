from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_business_rates(Variable):
    value_type = float
    entity = Firm
    label = "Business rates of the firm"
    documentation = (
        "Net business rates (non-domestic rates) the firm pays in England, "
        "Wales, Scotland or Northern Ireland: gross rates plus the "
        "Transitional Relief Supplement less reliefs, not below zero. A firm "
        "with several properties (firm_n_properties) that gives "
        "firm_largest_property_rateable_value is rated property by property; "
        "otherwise its rateable value (the net annual value in Northern "
        "Ireland) is treated as one aggregate property. Northern "
        "Ireland is modelled from 2023-24; a firm without "
        "firm_northern_ireland_district takes the simple mean of the "
        "councils' district rates."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA"

    def formula(firm, period, parameters):
        gross = firm("firm_gross_business_rates", period)
        supplement = firm("firm_transitional_relief_supplement", period)
        reliefs = firm("firm_business_rates_reliefs", period)
        return max_(gross + supplement - reliefs, 0)
