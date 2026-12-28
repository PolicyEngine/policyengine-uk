from policyengine_uk.model_api import *


class firm_contracts_for_difference_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Contracts for Difference difference payments received by the firm (net)"
    documentation = (
        "An amount supplied, not a computed rule: the net difference payments "
        "the firm received in the year under its Contracts for Difference "
        "with the Low Carbon Contracts Company, which levies electricity "
        "suppliers, so this is levy-funded support. The contract is two-way: "
        "when the market reference price is above the strike price the "
        "generator pays back, so the value may be negative. Supplied rather "
        "than computed because each contract has its own strike price, set "
        "by auction or negotiation. Clean Industry Bonus payments, which are "
        "made on top of a contract, are entered here too. Defaults to 0. It "
        "is not netted off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/contracts-for-difference-cfd-allocation-round-7-results/contracts-for-difference-allocation-round-7-results-accessible-webpage"
