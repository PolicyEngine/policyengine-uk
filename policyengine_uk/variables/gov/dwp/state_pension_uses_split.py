from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_split_applies


class state_pension_uses_split(Variable):
    value_type = bool
    entity = Person
    label = "Whether a supplied split gives the State Pension"
    documentation = (
        "Whether the model takes the year's basic, new and additional State "
        "Pension from a supplied split (state_pension_flat_share, "
        "state_pension_addon_weekly_base and state_pension_split_type). The "
        "model works it out. An export with calculated values gives it with "
        "the three components, since a simulation loaded from the export takes "
        "those as supplied and sets the split aside. The amounts that overlap "
        "with Carer's Allowance and Carer Support Payment then follow it for "
        "as long as the components are what the split gives under the current "
        "policy, to within a penny a year each. A component that has been "
        "replaced, or that a reform would change, counts as it stands."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        assessed = person("state_pension_use_assessed_category_d", period)
        if np.all(assessed):
            return np.zeros_like(assessed)
        return state_pension_split_applies(person, period, applies=~assessed)
