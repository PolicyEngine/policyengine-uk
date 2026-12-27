from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_packaging_green_share(Variable):
    label = "Share of the firm's household packaging rated green"
    documentation = (
        "Share of the firm's household packaging tonnes with a green RAM "
        "rating, applied to every material. Packaging not rated green or "
        "amber (firm_packaging_amber_share) is red. Ratings that differ by material are not modelled. Modulation starts with the "
        "2026 assessment year (reg 64(1)), so the share has no effect in "
        "2025. A negative share counts as 0, and the green share is cut so "
        "that red and green together do not exceed 1. Defaults to 0. "
        "Packaging the firm has not assessed is red, not green or amber: "
        "see firm_packaging_red_share."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "/1"
    reference = "https://www.legislation.gov.uk/uksi/2024/1332/regulation/64"
