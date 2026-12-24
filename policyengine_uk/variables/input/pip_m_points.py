from policyengine_uk.model_api import *


class pip_m_points(Variable):
    label = "PIP mobility points"
    documentation = "Total descriptor points scored across the two Schedule 1 Part 3 mobility activities. Used to derive `pip_m_category` when the category is not provided as input. To enter a descriptor for each activity instead, use the inputs whose names start `pip_m_`, such as `pip_m_moving_around`; a total given here for the same year takes precedence over them. The default of -1 means the person was not assessed; 0 is an assessment that scored no points."
    entity = Person
    definition_period = YEAR
    value_type = int
    default_value = -1
