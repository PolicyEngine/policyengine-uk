from policyengine_uk.model_api import *


class confirmed_off_grid_heating_bills(Variable):
    label = "Are these household heating bills including VAT?"
    documentation = (
        "Confirm only wholly qualifying domestic heating oil, bottled gas or "
        "solid fuel bills including VAT. Exclude road fuel and mixed use. "
        "The combined bills count up to reported housing spending when given."
    )
    entity = Household
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/1994/23/schedule/7A"
