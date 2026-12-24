from policyengine_uk.model_api import *


class school_meals_school_in_england(Variable):
    """Whether the assessed school is in England. This records the school location separately from the pupil's residence."""

    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "School assessed for free school lunches is in England"
    reference = ("https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB",)
    set_input = set_input_dispatch_by_period
