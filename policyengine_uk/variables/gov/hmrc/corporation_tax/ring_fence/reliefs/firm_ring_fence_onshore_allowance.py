from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_onshore_allowance(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence activated onshore allowance"
    documentation = (
        "Onshore allowance activated in the year: 75% of the year's relievable "
        "onshore expenditure plus the unactivated balance brought forward, up "
        "to the relevant income of the sites. It reduces adjusted ring fence "
        "profits, not below nil, and so the supplementary charge; any part "
        "above them is carried forward, which is not modelled. Not modelled "
        "either: limits site by site, transfers between sites and changes in "
        "equity share."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356C",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356D",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356E",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.ring_fence.reliefs.onshore_allowance_rate

        def supplied(name):
            return max_(firm(f"firm_ring_fence_onshore_{name}", period), 0)

        unactivated = rate * supplied("expenditure") + supplied(
            "unactivated_allowance_brought_forward"
        )
        return min_(unactivated, supplied("relevant_income"))
