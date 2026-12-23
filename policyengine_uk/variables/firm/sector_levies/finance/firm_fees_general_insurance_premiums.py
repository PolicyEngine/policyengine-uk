from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_general_insurance_premiums(Variable):
    value_type = float
    entity = Firm
    label = "Gross written premium for fees purposes, general insurance"
    documentation = (
        "Gross written premium for fees purposes of a general insurer (FCA "
        "fee block A.3, PRA fee block A3, FOS industry block 2), in pounds."
        " Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
