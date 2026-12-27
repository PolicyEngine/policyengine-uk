from policyengine_uk.model_api import *


class firm_wales_community_pharmacy_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS community pharmacy income (Wales)"
    documentation = (
        "An amount supplied, not a computed rule: all NHS income the firm "
        "received in the year as a community pharmacy in Wales, drug cost "
        "reimbursement and any share of an advance payment included. "
        "England pharmacy income is in firm_community_pharmacy_income and "
        "the other England pharmacy inputs. Revenue for a service sold to "
        "the state, not support: a term of the firm_public_service_income "
        "memo, which is in no total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.wales/node/80449"
