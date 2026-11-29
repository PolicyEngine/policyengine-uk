from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_cap_split


class state_pension_addon_weekly_base(Variable):
    label = "Weekly CPI-linked State Pension in the data year"
    documentation = (
        "Microcosm can supply the part of the reported State Pension linked "
        "to September CPI, in data-year pounds per week. Exclude the age "
        "addition. Supply both parts to change the split. By default, the "
        "model assigns the part of the report above the full rate to this part."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = f"{GBP}/week"

    def formula(person, period, parameters):
        return state_pension_cap_split(
            person, period, parameters, data_year_type=True
        ).addon_weekly
