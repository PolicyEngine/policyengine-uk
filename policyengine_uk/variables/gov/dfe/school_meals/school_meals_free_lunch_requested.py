from policyengine_uk.model_api import *


class school_meals_free_lunch_requested(Variable):
    """Whether a request for school lunches free of charge has been made by the pupil or on the pupil's behalf to the body responsible for the assessed school. A request for a paid lunch does not satisfy this fact."""

    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "Free school lunches requested for the pupil at the assessed school"
    reference = ("https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB",)
    set_input = set_input_dispatch_by_period
