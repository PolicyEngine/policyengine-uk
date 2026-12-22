from policyengine_uk.model_api import *


class firm_citb_other_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Other CITB grants received"
    documentation = (
        "An amount supplied, not a computed rule: CITB grants the firm "
        "received in the year other than those counted in the other CITB "
        "inputs (such as short course, long qualification, management and "
        "supervision qualification, and specialist programme grants). Their "
        "rates vary by course, so the firm supplies the total. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.citb.co.uk/funding-support/grants/apprenticeship-grants"
