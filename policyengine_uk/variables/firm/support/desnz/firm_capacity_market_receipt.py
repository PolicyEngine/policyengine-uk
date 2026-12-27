from policyengine_uk.model_api import *


class firm_capacity_market_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Capacity Market payments received by the firm"
    documentation = (
        "An amount supplied, not a computed rule: capacity payments the firm "
        "received in the year under its Capacity Market agreements, funded "
        "by a supplier charge on electricity suppliers, so levy-funded "
        "support. Each agreement carries the clearing price of its own "
        "auction, so the amount is supplied rather than computed. Penalties "
        "for failing to deliver are not modelled separately; supply the net "
        "amount. Defaults to 0. It is not netted off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/contracts-for-difference-and-capacity-market-scheme-update-2026/contracts-for-difference-and-capacity-market-scheme-update-2026-accessible-html"
