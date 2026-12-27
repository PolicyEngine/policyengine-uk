from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_funds_under_management(Variable):
    value_type = float
    entity = Firm
    label = "Funds under management for regulatory fees"
    documentation = (
        "Funds under management of a portfolio manager in FCA fee block "
        "A.7, in pounds. Class 1(A) and 1(B) discounts are not modelled. "
        "Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
