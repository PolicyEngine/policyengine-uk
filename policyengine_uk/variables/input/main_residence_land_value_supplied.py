from policyengine_uk.model_api import *


class main_residence_land_value_supplied(Variable):
    label = "Main residence land value supplied"
    documentation = (
        "Whether main_residence_land_value is supplied for this household, "
        "including a supplied zero. False is the default and keeps the "
        "regional estimate in household_land_value, regardless of the "
        "numeric value. This annual coverage flag is not uprated."
    )
    entity = Household
    definition_period = YEAR
    value_type = bool
    default_value = False
