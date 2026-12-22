from policyengine_uk.model_api import *


class firm_scotland_community_pharmacy_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS community pharmacy income (Scotland)"
    documentation = (
        "An amount supplied, not a computed rule: all NHS income the firm "
        "received in the year as a community pharmacy in Scotland, drug "
        "cost reimbursement included. England pharmacy income is in "
        "firm_community_pharmacy_income and the other England pharmacy "
        "inputs. Revenue for a service sold to the state, not support: a "
        "term of the firm_public_service_income memo, which is in no total. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.parliament.scot/chamber-and-committees/research-prepared-for-parliament/research-briefings/2026/8/13/sb-2655/funding-primary-care"
