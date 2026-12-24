from policyengine_uk.model_api import *


class school_meals_registered_pupil(Variable):
    """Whether the person is a registered pupil at the school to which the other school-meals facts refer."""

    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "Registered pupil at the school assessed for free school lunches"
    reference = ("https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB",)
    set_input = set_input_dispatch_by_period
