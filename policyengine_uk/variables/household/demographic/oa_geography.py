"""UK Output Area (OA) anchored geography variables derived via ``microcosm-geo``."""

from policyengine_uk.model_api import *
from policyengine_uk.utils.oa_resolver import effective_oa_code, lookup_oas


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
        return lookup_oas(effective_oa_code(household, period)).lsoa_code


class msoa_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "MSOA / Intermediate Zone code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(effective_oa_code(household, period)).msoa_code


class local_authority_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Local Authority District GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        attrs = lookup_oas(effective_oa_code(household, period))
        if (
            attrs.legacy_local_authority_code is not None
            and attrs.legacy_local_authority is not None
        ):
            from microcosm.geo.countries.uk import (
                UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR,
            )

            year = period.start.year
            return np.array(
                [
                    leg_cd
                    if (
                        leg_cd
                        and year
                        < UK_LEGACY_LOCAL_AUTHORITY_ABOLITION_YEAR.get(leg_nm, 2023)
                    )
                    else cur_cd
                    for cur_cd, leg_cd, leg_nm in zip(
                        attrs.local_authority_code.tolist(),
                        attrs.legacy_local_authority_code.tolist(),
                        attrs.legacy_local_authority.tolist(),
                    )
                ],
                dtype=str,
            )
        return attrs.local_authority_code


class ward_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Electoral Ward GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(effective_oa_code(household, period)).ward_code


class constituency_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Westminster Parliamentary Constituency (2024) GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(effective_oa_code(household, period)).constituency_code


class region_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Region GSS code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(effective_oa_code(household, period)).region_code


class itl3_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "ITL3 code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(effective_oa_code(household, period)).itl3_code


class itl2_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "ITL2 code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(effective_oa_code(household, period)).itl2_code


class itl1_code(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "ITL1 code"
    definition_period = YEAR

    def formula(household, period, parameters):
        return lookup_oas(effective_oa_code(household, period)).itl1_code


class la_code_oa(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Local Authority District GSS code (OA alias)"
    definition_period = YEAR

    def formula(household, period, parameters):
        return household("local_authority_code", period)


class constituency_code_oa(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Westminster Parliamentary Constituency (2024) GSS code (OA alias)"
    definition_period = YEAR

    def formula(household, period, parameters):
        return household("constituency_code", period)


class region_code_oa(Variable):
    value_type = str
    default_value = ""
    entity = Household
    label = "Region GSS code (OA alias)"
    definition_period = YEAR

    def formula(household, period, parameters):
        return household("region_code", period)
