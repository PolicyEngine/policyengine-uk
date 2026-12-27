from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rd_relief_in_ring_fence(Variable):
    value_type = bool
    entity = Firm
    label = "Firm R&D relief belongs to its supplied ring fence profits"
    documentation = (
        "Whether the company's R&D is in a ring fence trade "
        "(firm_rd_in_ring_fence_trade) and its ring fence figures are supplied: "
        "firm_ring_fence_profits_supplied is true or any of them is not 0. The "
        "R&D expenditure credit or SME additional deduction then goes into its "
        "ring fence profits. Otherwise it stays with ordinary trading profit."
    )
    definition_period = YEAR
    defined_for = "firm_liable_to_corporation_tax"
    reference = ("https://www.legislation.gov.uk/ukpga/2010/4/section/279",)

    def formula(firm, period, parameters):
        figures = [
            "firm_ring_fence_profits",
            "firm_ring_fence_financing_costs",
            "firm_ring_fence_investment_expenditure",
            "firm_ring_fence_relevant_income",
            "firm_ring_fence_unactivated_allowance_brought_forward",
            "firm_ring_fence_activated_allowance_brought_forward",
            "firm_ring_fence_decommissioning_expenditure",
            "firm_ring_fence_plant_expenditure",
            "firm_ring_fence_onshore_expenditure",
            "firm_ring_fence_onshore_relevant_income",
            "firm_ring_fence_onshore_unactivated_allowance_brought_forward",
            "firm_ring_fence_cluster_area_expenditure",
            "firm_ring_fence_cluster_area_relevant_income",
            "firm_ring_fence_cluster_area_unactivated_allowance_brought_forward",
            "firm_ring_fence_losses_brought_forward",
            "firm_ring_fence_losses_brought_forward_financing_costs",
            "firm_ring_fence_supplement_pool_brought_forward",
        ]
        supplied = firm("firm_ring_fence_profits_supplied", period)
        for figure in figures:
            supplied = supplied | (firm(figure, period) != 0)
        return supplied & firm("firm_rd_in_ring_fence_trade", period)
