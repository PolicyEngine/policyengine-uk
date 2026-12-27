from policyengine_uk.model_api import *


class firm_crown_estate_option_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "The Crown Estate offshore wind option fees (Round 4)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the yearly "
        "option fees the firm pays The Crown Estate under Round 4 offshore "
        "wind option agreements, set by the developer's auction bid (£ per "
        "MW) and paid until each project enters construction. A commercial "
        "payment under contract, not a statutory rate. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.thecrownestate.co.uk/news/the-crown-estate-reports-strong-results"
    )


class firm_crown_estate_seabed_rents_paid(Variable):
    value_type = float
    entity = Firm
    label = "The Crown Estate offshore wind farm seabed rents"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the rent the "
        "firm pays The Crown Estate under its offshore wind farm seabed "
        "leases in England, Wales and Northern Ireland, on the terms of "
        "each lease. A commercial payment under contract, not a statutory "
        "rate. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.thecrownestate.co.uk/news/the-crown-estate-reports-strong-results"
    )
