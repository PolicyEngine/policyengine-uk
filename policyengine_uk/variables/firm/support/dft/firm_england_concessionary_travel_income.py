from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_england_concessionary_travel_income(Variable):
    value_type = float
    entity = Firm
    label = "England concessionary travel reimbursement received by the firm"
    documentation = (
        "Reimbursement the firm receives from travel concession authorities "
        "in England for journeys under the English National Concessionary "
        "Travel Scheme (Transport Act 2000 ss. 145A, 149 and 150; Mandatory "
        "Travel Concession (England) Regulations 2011 reg. 9). This is an "
        "amount supplied, not a computed rule: each authority sets its own "
        "reimbursement method, and DfT's calculator is guidance only. The "
        "authority pays the fare on the passenger's behalf, so this is "
        "revenue, not support: a term of the firm_public_service_income "
        "memo, not of firm_support_received. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/guidance-on-reimbursing-bus-operators-for-concessionary-travel"
