from policyengine_uk.model_api import *
from policyengine_uk.utils.qualifying_rent import has_qualifying_rent_liability


class uc_has_qualifying_rent_liability(Variable):
    value_type = bool
    entity = Person
    label = "Has qualifying rent liability for Universal Credit"
    definition_period = YEAR

    def formula(person, period, parameters):
        return has_qualifying_rent_liability(person, period, "uc_rent_liability_status")
