from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_packaging_red_share(Variable):
    label = "Share of the firm's household packaging rated red or not assessed"
    documentation = (
        "Share of the firm's household packaging tonnes charged the red fee, "
        "applied to every material: packaging with a red rating under the "
        "recycling assessment methodology, and packaging the firm has not "
        "assessed, which the scheme administrator must treat as the least "
        "sustainable in its category (reg 64(8)); the guidance lists "
        "packaging that has not been assessed among the automatic reds. "
        "Unless supplied, it is what the green and amber shares leave: "
        "1 less firm_packaging_green_share and firm_packaging_amber_share, "
        "between 0 and 1. A firm that supplies tonnes and no shares is "
        "therefore charged the red fee on all of them, as one that has "
        "assessed nothing would be. Ratings that differ by material are not "
        "modelled. Modulation starts with the 2026 assessment year "
        "(reg 64(1)), so the share has no effect in 2025. A supplied red "
        "share above 1 counts as 1, and a negative share as 0."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/64",
        "https://www.gov.uk/guidance/recycling-assessment-methodology-how-to-assess-your-packaging-waste",
    )

    def formula(firm, period, parameters):
        green = max_(firm("firm_packaging_green_share", period), 0)
        amber = max_(firm("firm_packaging_amber_share", period), 0)
        return min_(max_(1 - green - amber, 0), 1)
