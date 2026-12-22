from policyengine_uk.model_api import *


class firm_ni_community_pharmacy_income(Variable):
    value_type = float
    entity = Firm
    label = "Health service community pharmacy income (Northern Ireland)"
    documentation = (
        "An amount supplied, not a computed rule: All health service income "
        "the firm received in the year as a community pharmacy in Northern "
        "Ireland, drug cost reimbursement included. England pharmacy income "
        "is in firm_community_pharmacy_income and the other England "
        "pharmacy inputs. Revenue for a service sold to the state, not "
        "support: a term of the firm_public_service_income memo, which is "
        "in no total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
