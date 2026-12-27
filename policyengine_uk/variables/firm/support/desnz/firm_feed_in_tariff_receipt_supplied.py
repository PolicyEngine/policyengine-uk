from policyengine_uk.model_api import *


class firm_feed_in_tariff_receipt_supplied(Variable):
    value_type = float
    entity = Firm
    label = "Feed-in Tariff payments received, as supplied by the firm"
    documentation = (
        "An amount supplied, not a computed rule: the Feed-in Tariff "
        "generation and export payments the firm received in the year. When "
        "above 0 it replaces the computed firm_feed_in_tariff_receipt; the "
        "two are never added. Use it when the firm has installations on "
        "different tariffs or knows its actual payments. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
