from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class supplementary_charge(Variable):
    value_type = float
    entity = Firm
    label = "Supplementary charge on ring fence profits"
    documentation = (
        "Supplementary charge on a company's oil and gas extraction profits "
        "before financing costs, less activated investment allowance. The charge "
        "is treated as if it were corporation tax (section 330(1)). Like the bank "
        "surcharge it is a separate variable here, and the R&D expenditure credit "
        "is not set against it at step 1, following HMRC's guidance on form "
        "CT600L, which limits step 1 to the corporation tax in box 475. The "
        "rate is day-weighted from 20% to 10% in 2015-16. The onshore and "
        "cluster area allowances "
        "(firm_ring_fence_onshore_and_cluster_area_allowances) come off with "
        "the activated investment allowance. Ring fence losses brought "
        "forward come off first, without the financing costs in them "
        "(firm_adjusted_ring_fence_profits). Not modelled: decommissioning "
        "relief beyond the decommissioning special allowance and the supplied "
        "carry-back repayment."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/330",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332E",
        "https://www.gov.uk/guidance/supplementary-pages-ct600l-research-and-development",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.ring_fence.supplementary_charge.rate
        profits = firm("firm_adjusted_ring_fence_profits", period)
        allowance = firm("firm_ring_fence_activated_allowance", period) + firm(
            "firm_ring_fence_onshore_and_cluster_area_allowances", period
        )
        return rate * max_(profits - allowance, 0)
