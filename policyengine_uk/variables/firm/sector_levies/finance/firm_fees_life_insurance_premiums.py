from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_life_insurance_premiums(Variable):
    value_type = float
    entity = Firm
    label = "Gross written premium for fees purposes, life insurance"
    documentation = (
        "Gross written premium for fees purposes of a life insurer (FCA fee"
        " block A.4, PRA fee block A4, FOS industry block 4), in pounds. "
        "Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
