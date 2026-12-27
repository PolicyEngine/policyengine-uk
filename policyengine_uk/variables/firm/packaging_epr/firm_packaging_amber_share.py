from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_packaging_amber_share(Variable):
    label = "Share of the firm's household packaging rated amber"
    documentation = (
        "Share of the firm's household packaging tonnes with an amber "
        "rating under the recycling assessment methodology, charged the base "
        "fee, applied to every material. Ratings that differ by material are "
        "not modelled. Defaults to 0. Packaging the firm has not rated green "
        "or amber is red (firm_packaging_red_share), because packaging it has "
        "not assessed is treated as the least sustainable in its category "
        "(reg 64(8)). A negative share counts as 0. Ignored where "
        "firm_packaging_red_share is supplied."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/64",
        "https://www.gov.uk/guidance/recycling-assessment-methodology-how-to-assess-your-packaging-waste",
    )
