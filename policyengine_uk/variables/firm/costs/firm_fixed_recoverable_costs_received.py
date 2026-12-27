from policyengine_uk.model_api import *


class firm_fixed_recoverable_costs_received(Variable):
    value_type = float
    entity = Firm
    label = "Fixed recoverable costs the firm received from the other party (memo)"
    documentation = (
        "Fixed recoverable costs the firm received in the year as the "
        "receiving party (usually the winning party) in civil claims in "
        "England and Wales under CPR Part 45, on the same tables. A memo "
        "in no total: the money comes from another private party, so it "
        "is neither support nor public service income. An amount "
        "supplied, not a computed rule. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2023/572/schedule/3/made",
        "https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part45-fixed-costs/practice-direction-45-fixed-costs",
    )
