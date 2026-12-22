from policyengine_uk.model_api import *


class firm_app_fraud_reimbursement_paid(Variable):
    value_type = float
    entity = Firm
    label = "APP fraud reimbursement the firm paid or contributed"
    documentation = (
        "An amount supplied, not a computed rule: what the firm, as a "
        "payment service provider, paid customers or contributed to other "
        "providers in the year under the authorised push payment fraud "
        "reimbursement rules (PSR Specific Direction 19 and the CHAPS "
        "rules), up to £85,000 a claim less an excess of up to £100. A "
        "term of firm_penalties_and_awards through the fee table. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.psr.org.uk/information-for-consumers/app-fraud-reimbursement-protections/"
