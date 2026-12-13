from policyengine_uk.model_api import *
from policyengine_uk.utils.qualifying_rent import has_qualifying_rent_liability


class housing_benefit_has_qualifying_rent_liability(Variable):
    value_type = bool
    entity = Person
    label = "Has qualifying rent liability for Housing Benefit"
    definition_period = YEAR

    def formula(person, period, parameters):
        return has_qualifying_rent_liability(
            person, period, "housing_benefit_rent_liability_status"
        )
