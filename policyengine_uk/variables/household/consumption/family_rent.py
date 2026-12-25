from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import (
    recorded_personal_rent,
    rent_multiplier,
)


class family_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Gross rent for the family"
    documentation = (
        "Sum of the rent liabilities of family members, including rent they "
        "pay to the householder as boarders or lodgers."
    )
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        recorded = recorded_personal_rent(benunit.members, period)
        return benunit.sum(recorded) * rent_multiplier(benunit, period)
