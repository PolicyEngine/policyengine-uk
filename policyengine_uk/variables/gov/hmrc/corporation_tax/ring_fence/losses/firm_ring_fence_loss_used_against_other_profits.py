from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import ring_fence_loss_relief


class firm_ring_fence_loss_used_against_other_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence loss of the year used against its other profits"
    documentation = (
        "This year's ring fence loss, after R&D relief, set against the "
        "company's profits outside the ring fence where "
        "firm_claims_ring_fence_loss_against_other_profits is true, up to "
        "those profits. It comes before charitable donations, group relief "
        "and losses brought forward, and the 50% restriction does not apply "
        "to it."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/37",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/137",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/189",
    )

    def formula(firm, period, parameters):
        profits = firm("firm_profits_before_losses", period)
        return ring_fence_loss_relief(firm, period, profits)
