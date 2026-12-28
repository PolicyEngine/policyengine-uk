from policyengine_uk.model_api import *


class MinimumIncomeStandardResearchCase(Enum):
    SINGLE_WORKING_AGE = "Single working-age adult"
    PENSIONER_COUPLE = "Pensioner couple"
    LONE_PARENT_TWO_CHILDREN = (
        "Lone parent with two children aged 2–4 and primary school age"
    )
    COUPLE_TWO_CHILDREN = "Couple with two children aged 2–4 and primary school age"
    UNKNOWN = "No research case selected"


class minimum_income_standard_research_case(Variable):
    value_type = Enum
    possible_values = MinimumIncomeStandardResearchCase
    default_value = MinimumIncomeStandardResearchCase.UNKNOWN
    entity = Household
    definition_period = YEAR
    label = "Minimum Income Standard research case"
    documentation = (
        "Explicit choice of one of the four household examples in JRF's "
        "April 2026 Minimum Income Standard budgets. The model does not infer "
        "or verify the household's composition or circumstances. UNKNOWN "
        "leaves the benchmark unselected."
    )
    reference = (
        "https://www.jrf.org.uk/income-savings-and-debt/"
        "a-minimum-income-standard-for-the-united-kingdom-in-2026"
        "#section-33666-title"
    )
