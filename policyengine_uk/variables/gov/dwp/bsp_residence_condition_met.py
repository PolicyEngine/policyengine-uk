from policyengine_uk.model_api import *


class bsp_residence_condition_met(Variable):
    value_type = bool
    entity = Person
    label = "Bereavement Support Payment residence condition"
    documentation = (
        "Whether the survivor meets the residence condition at the date of death. "
        "Assumes qualifying residence unless supplied as false."
    )
    definition_period = ETERNITY
    default_value = True
    reference = "https://www.legislation.gov.uk/ukpga/2014/19/section/30"
