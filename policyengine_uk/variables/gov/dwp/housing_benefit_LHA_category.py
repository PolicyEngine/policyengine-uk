from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_category import LHACategory


class housing_benefit_LHA_category(Variable):
    value_type = Enum
    entity = BenUnit
    label = "LHA category of dwelling (Housing Benefit)"
    documentation = (
        "The model selects shared accommodation for a young individual "
        "with no non-dependant or for a one-bedroom claim flagged as "
        "sharing accommodation. It suppresses both branches when its "
        "severe disability premium flag applies. Other claims use the "
        "bedroom count, capped at four. The working-age and pension-age "
        "regulations have distinct shared-rate conditions. The model uses "
        "housing_benefit_shares_accommodation as a proxy for exclusive use "
        "and has no care-leaver input."
    )
    definition_period = YEAR
    possible_values = LHACategory
    default_value = LHACategory.C
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/1997/1984/schedule/3B",
        "https://www.legislation.gov.uk/uksi/1997/1995/schedule/3B",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2008/100/schedule",
    )

    def formula(benunit, period, parameters):
        rooms = benunit("housing_benefit_LHA_allowed_bedrooms", period.this_year)
        # Schedule 3 paragraph 14 (severe disability premium) applies.
        severe_disability = benunit(
            "housing_benefit_severe_disability_premium_applies", period
        )
        # The young-individual branch follows working-age regulation
        # 13D(2)(a)(i) in Great Britain and 14D(2)(a)(i) in Northern Ireland.
        young_individual = (
            benunit("is_housing_benefit_young_individual", period)
            & ~benunit("housing_benefit_has_non_dependant", period)
            & ~severe_disability
        )
        # For regulation 13D(2)(a)(ii), use the shared accommodation flag as
        # a proxy for the exclusive-use conditions in regulation 13D(2)(b).
        one_bedroom_shared = (
            (rooms == 1)
            & benunit("housing_benefit_shares_accommodation", period)
            & ~severe_disability
        )
        return select(
            [
                young_individual | one_bedroom_shared,
                rooms == 1,
                rooms == 2,
                rooms == 3,
                rooms > 3,
            ],
            [
                LHACategory.A,
                LHACategory.B,
                LHACategory.C,
                LHACategory.D,
                LHACategory.E,
            ],
        )
