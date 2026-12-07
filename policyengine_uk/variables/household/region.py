from policyengine_uk.model_api import *
from policyengine_uk.utils.oa_resolver import (
    effective_oa_code,
    latest_stored_enum_names,
    lookup_oas,
)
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
        oa = effective_oa_code(household, period)
        attrs = lookup_oas(oa)
        if attrs.matched.all():
            return Region.encode(attrs.region)
        prior = latest_stored_enum_names(
            household.simulation.get_holder("region"),
            period,
            household.simulation.branch_name,
            Region,
        )
        fallback = prior if prior is not None else Region.LONDON.name
        resolved = np.where(attrs.matched, attrs.region, fallback)
        return Region.encode(resolved)
