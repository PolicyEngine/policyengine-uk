from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_packaging_red_share(Variable):
    label = "Share of the firm's household packaging rated red or not assessed"
    documentation = (
        "Share of the firm's household packaging tonnes charged the red fee, "
        "applied to every material: packaging with a red rating under the "
        "recycling assessment methodology, and packaging the firm has not "
        "assessed, which the scheme administrator must treat as the least "
        "sustainable in its category (reg 64(8)). The rest is amber, the "
        "base fee, unless the green share says otherwise. Ratings that "
        "differ by material are not modelled. Modulation starts with the "
        "2026 assessment year (reg 64(1)), so the share has no effect in "
        "2025. A red share above 1 counts as 1, and a negative share as 0. "
        "Defaults to 0, so a firm that supplies tonnes and no shares is "
        "charged the amber fee on all of them. That is too low for "
        "packaging the firm has not assessed: in 2026-27 the red fee is "
        "about 20% above the amber fee. Set this to 1 for a firm that has "
        "assessed nothing."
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
