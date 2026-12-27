from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_life_insurance_liabilities(Variable):
    value_type = float
    entity = Firm
    label = "Best estimate liabilities for fees purposes, life insurance"
    documentation = (
        "Best estimate liabilities for fees purposes of a life insurer (FCA"
        " fee block A.4, PRA fee block A4), in pounds. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
