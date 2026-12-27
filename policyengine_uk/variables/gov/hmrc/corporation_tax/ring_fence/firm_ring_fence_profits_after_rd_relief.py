from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_profits_after_rd_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence profits after R&D relief"
    documentation = (
        "Supplied ring fence profits plus the R&D expenditure credit, which is a "
        "receipt of the trade, or less the SME additional deduction, where the "
        "R&D belongs to the ring fence trade. Negative for a loss."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/276",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042H",
    )

    def formula(firm, period, parameters):
        relief = firm("firm_rd_expenditure_credit", period) - firm(
            "firm_rd_additional_deduction", period
        )
        in_ring_fence = firm("firm_rd_relief_in_ring_fence", period)
        return firm("firm_ring_fence_profits_after_reliefs", period) + where(
            in_ring_fence, relief, 0
        )
