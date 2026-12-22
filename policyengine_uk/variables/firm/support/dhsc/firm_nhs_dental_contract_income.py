from policyengine_uk.model_api import *


class firm_nhs_dental_contract_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS dental contract income (England)"
    documentation = (
        "An amount supplied, not a computed rule: NHS income the firm "
        "received in the year under a dental contract in England. Contract "
        "values are agreed with the commissioner for each contract, so the "
        "firm supplies the amount. Revenue for a service sold to the state, "
        "not support: a term of the firm_public_service_income memo, which "
        "is in no total. Scotland, Wales and Northern Ireland dental income "
        "is in firm_scotland_nhs_dental_income, "
        "firm_wales_nhs_dental_income and firm_ni_dental_income. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.england.nhs.uk/long-read/nhs-dentistry-quality-payment-reforms-contractual-guidance/"
