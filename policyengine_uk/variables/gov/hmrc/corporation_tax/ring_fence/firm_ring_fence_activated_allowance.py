from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_activated_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence activated investment allowance"
    documentation = (
        "Investment allowance that can reduce this year's adjusted ring fence "
        "profits: 62.5% of the year's relievable investment expenditure plus the "
        "unactivated balance brought forward, up to the relevant income of the "
        "fields, plus the activated balance brought forward. Any part above the "
        "adjusted ring fence profits is carried forward, which is not modelled. "
        "Not modelled either: limits field by field, transfers of a share in a "
        "field and the older field allowances. The onshore and cluster area "
        "allowances are firm_ring_fence_onshore_and_cluster_area_allowances."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332C",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332E",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332F",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.ring_fence.supplementary_charge.investment_allowance_rate

        def supplied(name):
            return max_(firm(f"firm_ring_fence_{name}", period), 0)

        unactivated = rate * supplied("investment_expenditure") + supplied(
            "unactivated_allowance_brought_forward"
        )
        activated = min_(unactivated, supplied("relevant_income"))
        return activated + supplied("activated_allowance_brought_forward")
