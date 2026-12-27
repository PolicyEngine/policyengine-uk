from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    characteristics,
    property_values,
    total_over_properties,
)


class firm_crossrail_business_rate_supplement(Variable):
    value_type = float
    entity = Firm
    label = "Crossrail business rate supplement"
    documentation = (
        "The Greater London Authority's Crossrail business rate supplement: "
        "for a firm paying English rates in London, the rate times the "
        "rateable value of each property whose value is above the threshold, "
        "reduced by the share of the firm's bill before other reliefs "
        "(firm_business_rates_before_other_reliefs) that its reliefs other "
        "than transitional relief take off, since reliefs apply to the "
        "supplement on the same basis and at the same percentage as to "
        "business rates and the supplement has no transitional relief. The "
        "share is the firm's, not each property's, and includes Supporting "
        "Small Business relief. "
        "Properties are as in firm_business_rates. A tax, separate from "
        "firm_business_rates and added beside it in firm_tax and "
        "firm_only_tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/7/section/13",
        "https://www.london.gov.uk/md3465-crossrail-business-rates-supplement-approval-policies-2026-27",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.crossrail_supplement
        if not p.modelled:
            return firm.empty_array()
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        charged = total_over_properties(
            facts, where(values > p.threshold, values * p.rate, 0)
        )
        bill = firm("firm_business_rates_before_other_reliefs", period)
        reliefs = firm("firm_business_rates_reliefs", period) - firm(
            "firm_transitional_relief", period
        )
        payable = where(bill > 0, np.clip(1 - reliefs / np.maximum(bill, 1), 0, 1), 1)
        return where(facts.england & facts.london, charged * payable, 0)
