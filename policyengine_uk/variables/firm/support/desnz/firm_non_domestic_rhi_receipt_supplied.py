from policyengine_uk.model_api import *


class firm_non_domestic_rhi_receipt_supplied(Variable):
    value_type = float
    entity = Firm
    label = "Non-domestic RHI payments received, as supplied by the firm"
    documentation = (
        "An amount supplied, not a computed rule: the GB non-domestic "
        "Renewable Heat Incentive payments the firm received in the year. "
        "When above 0 it replaces the computed firm_non_domestic_rhi_receipt; "
        "the two are never added. Use it for biomethane producers (three "
        "tiers by MWh), for several installations on different tariffs, or "
        "when the firm knows its actual payments. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
