from policyengine_uk.model_api import *


class firm_rent_smart_wales_agent_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Rent Smart Wales agent licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the Rent "
        "Smart Wales licence fee the firm pays as a letting or managing "
        "agent, graduated by portfolio size under the October 2020 fee "
        "policy. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://rentsmart.gov.wales/en/licensing/"
