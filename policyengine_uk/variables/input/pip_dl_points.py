from policyengine_uk.model_api import *


class pip_dl_points(Variable):
    label = "PIP daily living points"
    documentation = "Total descriptor points scored across the ten Schedule 1 Part 2 daily living activities. Used to derive `pip_dl_category` when the category is not provided as input. To enter a descriptor for each activity instead, use the inputs whose names start `pip_dl_`, such as `pip_dl_preparing_food`; a total given here for the same year takes precedence over them. The default of -1 means the person was not assessed; 0 is an assessment that scored no points."
    entity = Person
    definition_period = YEAR
    value_type = int
    default_value = -1
