from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import state_pension_cap_split


class state_pension_flat_share(Variable):
    label = "State Pension share of the full rate in the data year"
    documentation = (
        "Microcosm can supply the part of the reported State Pension linked "
        "to the full rate, as a share of the legislated full rate for the "
        "person's data-year pension type. Exclude the age addition. The model "
        "uses the share only while the type stays the same. Supply both "
        "parts to change the split. By default, the model assigns as much "
        "of the report as the full rate allows to this part."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"

    def formula(person, period, parameters):
        return state_pension_cap_split(
            person, period, parameters, data_year_type=True
        ).flat_share
