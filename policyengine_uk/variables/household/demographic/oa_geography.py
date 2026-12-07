"""UK Output Area (OA) anchored geography variables derived via ``microcosm-geo``."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.oa_resolver import lookup_oas


class oa_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Output Area code"
    documentation = (
        "9-character Census Output Area / Data Zone code (2021 EW OA, 2022 "
        "Scotland OA, or 2021 NI Data Zone) anchoring the deterministic UK "
        "geography spine."
    )
    definition_period = YEAR


class lsoa_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "LSOA / Data Zone code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).lsoa_code


class msoa_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "MSOA / Intermediate Zone code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).msoa_code


class local_authority_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Local Authority District GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).local_authority_code


class ward_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Electoral Ward GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).ward_code


class constituency_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Westminster Parliamentary Constituency (2024) GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).constituency_code


class region_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Region GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).region_code


class itl3_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "ITL3 code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).itl3_code


class itl2_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "ITL2 code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).itl2_code


class itl1_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "ITL1 code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).itl1_code


class postcode_district(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Postcode district (outward code)"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(household("oa_code", period)).postcode_district
