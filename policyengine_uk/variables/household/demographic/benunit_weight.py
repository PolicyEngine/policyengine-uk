from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import occupied_value


class benunit_weight(Variable):
    value_type = float
    entity = BenUnit
    label = "Weight factor for the benefit unit"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        # The largest of no weights is minus infinity.
        weight = benunit.max(benunit.members("person_weight", period))
        return occupied_value(benunit, weight)
