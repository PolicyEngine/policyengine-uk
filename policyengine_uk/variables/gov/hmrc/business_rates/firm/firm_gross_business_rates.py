from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    characteristics,
    multiplier,
    property_values,
    total_over_properties,
)


class firm_gross_business_rates(Variable):
    value_type = float
    entity = Firm
    label = "Gross business rates of the firm before reliefs"
    documentation = (
        "Rateable value times the business rates multiplier (the poundage in "
        "Scotland), before any relief and before "
        "the Transitional Relief Supplement. Modelled for England, Wales, "
        "Scotland and, from 2023-24, Northern Ireland, where it is the net "
        "annual value times the regional and district rates. The nation "
        "comes from firm_region; a firm in England also needs "
        "firm_in_england. A Northern Ireland firm without "
        "firm_northern_ireland_district takes the simple mean of the "
        "councils' district rates."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/7",
        "https://www.legislation.gov.uk/ssi/2026/68/made",
        "https://www.legislation.gov.uk/nisi/1977/2157/article/6",
    ]

    def formula(firm, period, parameters):
        rateable_value = firm("firm_rateable_value", period)
        average_multiplier = firm("firm_business_rates_multiplier", period)
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        by_property = total_over_properties(
            facts, values * multiplier(rates, facts, values)
        )
        modelled = facts.england | facts.wales | facts.scotland | facts.northern_ireland
        gross = where(
            facts.by_property, by_property, rateable_value * average_multiplier
        )
        return where(modelled, gross, 0)
