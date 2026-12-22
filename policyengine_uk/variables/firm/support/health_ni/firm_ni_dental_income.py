from policyengine_uk.model_api import *


class firm_ni_dental_income(Variable):
    value_type = float
    entity = Firm
    label = "Health service dental income (Northern Ireland)"
    documentation = (
        "An amount supplied, not a computed rule: Health service dental "
        "income the firm received in the year in Northern Ireland. England "
        "dental income is in firm_nhs_dental_contract_income. Revenue for a "
        "service sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
