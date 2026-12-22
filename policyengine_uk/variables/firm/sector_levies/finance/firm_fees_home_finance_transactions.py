from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_home_finance_transactions(Variable):
    value_type = float
    entity = Firm
    label = "Mortgages and home finance transactions for regulatory fees"
    documentation = (
        "Number of mortgages and home finance transactions, the tariff base"
        " of FCA fee block A.2 for FCA periodic fees and the money guidance"
        " levy. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
