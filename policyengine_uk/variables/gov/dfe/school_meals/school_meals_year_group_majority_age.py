from policyengine_uk.model_api import *


class school_meals_year_group_majority_age(Variable):
    """Age that the majority of children in the pupil's statutory year group will attain during the relevant school year. Zero records an unknown year group. This describes the school year group, not the pupil's individual age or a classroom."""

    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = 0
    label = "Age the majority of the assessed school year group attain during the school year"
    reference = ("https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB",)
    set_input = set_input_dispatch_by_period
