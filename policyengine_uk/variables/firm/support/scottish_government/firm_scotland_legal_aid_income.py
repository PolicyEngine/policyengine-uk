from policyengine_uk.model_api import *


class firm_scotland_legal_aid_income(Variable):
    value_type = float
    entity = Firm
    label = "Legal aid fees received (Scotland)"
    documentation = (
        "An amount supplied, not a computed rule: fees the firm received in "
        "the year from the Scottish Legal Aid Board for its own legal aid "
        "work, under the fee schedules in force. Disbursements passed on to "
        "others are left out. Revenue for a service sold to the state, not "
        "support: a term of the firm_public_service_income memo, which is "
        "in no total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2026/144/made"
