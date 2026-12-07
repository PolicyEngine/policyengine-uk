from policyengine_uk.model_api import *
from policyengine_uk.utils.oa_resolver import lookup_oas
from policyengine_uk.variables.household.demographic.geography import Region


class region(Variable):
    value_type = Enum
    possible_values = Region
    default_value = Region.LONDON
    entity = Household
    label = "region"
    documentation = "Area of the UK"
    definition_period = YEAR

    def formula(household, period, parameters):
        oa = household("oa_code", period)
        attrs = lookup_oas(oa)
        resolved = np.where(attrs.matched, attrs.region, Region.LONDON.name)
        return Region.encode(resolved)
