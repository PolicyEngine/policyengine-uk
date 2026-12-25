from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_split_input


class state_pension_flat_share(Variable):
    label = "State Pension share of the full rate in the data year"
    documentation = (
        "Supply the fraction of the legislated full weekly rate, from zero to one. "
        "Include state_pension_addon_weekly_base and state_pension_split_type "
        "for the dataset's first year, or the calculation year in a situation. "
        "The split applies to people over State Pension age in that year when "
        "the fitted BASIC or NEW type matches both years and the parts add up "
        "to the report less any age addition. All three components must use "
        "the model's formulas. Otherwise the model splits at the full rate. "
        "Where they do, invalid amounts or a missing monetary part raise an "
        "error. Where a component is supplied, redefined or abolished, the "
        "model sets the split aside without checking it."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"

    def formula(person, period, parameters):
        return state_pension_split_input(person, period, "state_pension_flat_share")
