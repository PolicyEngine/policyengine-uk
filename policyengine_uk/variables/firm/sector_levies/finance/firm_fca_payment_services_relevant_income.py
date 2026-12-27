from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fca_payment_services_relevant_income(Variable):
    value_type = float
    entity = Firm
    label = "FCA fee block G.3 relevant income"
    documentation = (
        "Relevant income of the firm's UK business for FCA fee block G.3: "
        "interest income, interest expenses, gross commissions and fees "
        "received and gross other operating income, calculated as the "
        "relevant indicator in paragraph 10(3) of Schedule 3 to the Payment "
        "Services Regulations, for the financial year ended in the calendar "
        "year ending 31 December before the fee year (FEES 4 Annex 11R "
        "Parts 3 and 4). For the Post Office, payment services business "
        "only. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s15",)
