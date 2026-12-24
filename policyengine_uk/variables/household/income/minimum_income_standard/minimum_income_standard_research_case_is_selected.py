from policyengine_uk.model_api import *


class minimum_income_standard_research_case_is_selected(Variable):
    value_type = bool
    default_value = False
    entity = Household
    definition_period = YEAR
    label = "Minimum Income Standard research case selected"
    documentation = (
        "Whether the household explicitly selects a published research case. "
        "This flag records the selection; the benchmark amounts separately "
        "require the supported research year."
    )

    def formula(household, period, parameters):
        research_case = household("minimum_income_standard_research_case", period)
        return research_case != research_case.possible_values.UNKNOWN
