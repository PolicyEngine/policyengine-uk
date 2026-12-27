from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_advisory_annual_income(Variable):
    value_type = float
    entity = Firm
    label = "Annual income in FCA fee block A.13"
    documentation = (
        "Annual income of an adviser, arranger, dealer or broker in FCA fee"
        " block A.13, in pounds. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
