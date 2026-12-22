from policyengine_uk.model_api import *


class firm_scottish_plant_health_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scottish plant health import fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Scottish "
        "Government plant health import inspection fees other than the "
        "headline rows of gov.fees.scottish_government: other commodity "
        "lines in Schedule 1, the EU, Liechtenstein and Swiss documentary "
        "fee (Schedule 2A), the reduced-rate and EU schedules (1A, 2, 2ZA) "
        "and extra fees (Schedule 3). A term of firm_statutory_fees through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2014/338/schedule/1"
