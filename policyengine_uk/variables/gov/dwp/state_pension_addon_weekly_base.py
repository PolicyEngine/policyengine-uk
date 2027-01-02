from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_split_input


class state_pension_addon_weekly_base(Variable):
    label = "Weekly CPI-linked State Pension in the data year"
    documentation = (
        "Supply the weekly amount linked to September CPI, excluding the age addition "
        "and any increase entered as state_pension_increase_in_payment. "
        "Include state_pension_flat_share and state_pension_split_type "
        "for the dataset's first year, or the person's report year in a situation. "
        "The split applies to people over State Pension age in that year when "
        "the fitted BASIC or NEW type matches both years and the parts add up "
        "to the report less any age addition. All three components must use "
        "the model's formulas. Otherwise the model splits at the full rate. "
        "Invalid amounts raise an error, and so does a missing monetary part in a "
        "dataset or for the year calculated. In a situation, a part missing from "
        "an earlier year's report is ignored with a warning."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = f"{GBP}/week"
    quantity_type = STOCK

    def formula(person, period, parameters):
        return state_pension_split_input(
            person, period, "state_pension_addon_weekly_base"
        )
