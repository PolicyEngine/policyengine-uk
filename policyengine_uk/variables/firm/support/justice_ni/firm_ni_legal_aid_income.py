from policyengine_uk.model_api import *


class firm_ni_legal_aid_income(Variable):
    value_type = float
    entity = Firm
    label = "Legal aid fees received (Northern Ireland)"
    documentation = (
        "An amount supplied, not a computed rule: fees the firm received in "
        "the year from the Legal Services Agency Northern Ireland for its "
        "own legal aid work. Disbursements passed on to others are left "
        "out. Revenue for a service sold to the state, not support: a term "
        "of the firm_public_service_income memo, which is in no total. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.justice-ni.gov.uk/articles/legal-aid-legislation-and-guidance"
    )
