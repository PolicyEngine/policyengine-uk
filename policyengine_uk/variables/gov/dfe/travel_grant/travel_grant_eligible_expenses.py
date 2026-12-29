from policyengine_uk.model_api import *
from policyengine_uk.utils.entries_for_one_year import calculate_without_carrying_over
from policyengine_uk.utils.monthly_facts import set_monthly_fact


class travel_grant_eligible_expenses(Variable):
    value_type = float
    entity = Person
    label = "Eligible expenses for Travel Grant"
    documentation = (
        "Eligible travel, visa, insurance, and related Travel Grant expenses. "
        "This must be set explicitly in simulations. "
        "Enter a total for one year or costs for individual months. "
        "Costs are added once from April to the following March."
    )
    definition_period = YEAR
    calculate_output = calculate_without_carrying_over
    set_input = set_monthly_fact
    unit = GBP
    default_value = 0
