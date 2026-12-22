from policyengine_uk.model_api import *


class firm_england_wales_legal_aid_income(Variable):
    value_type = float
    entity = Firm
    label = "Legal aid fees received (England and Wales)"
    documentation = (
        "An amount supplied, not a computed rule: Fees the firm received in "
        "the year from the Legal Aid Agency for its own criminal and civil "
        "legal aid work in England and Wales, under hundreds of fixed, "
        "graduated and hourly fees. Disbursements passed on to others are "
        "left out. Revenue for a service sold to the state, not support: a "
        "term of the firm_public_service_income memo, which is in no total. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2012/10/part/1"
