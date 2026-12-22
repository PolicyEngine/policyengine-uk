from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_first_year_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence plant first-year allowance"
    documentation = (
        "First-year allowance on plant or machinery for a ring fence trade: "
        "100% of firm_ring_fence_plant_expenditure. It is deducted in "
        "computing ring fence profits, so it reduces both corporation tax on "
        "them and the supplementary charge. Not modelled: the pool for any "
        "part not allowed in the first year, disposal values, and the "
        "withdrawal of the allowance for plant used outside the ring fence "
        "trade within five years (section 45G)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45F",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45G",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/52",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.ring_fence.reliefs.first_year_allowance_rate
        return rate * max_(firm("firm_ring_fence_plant_expenditure", period), 0)
