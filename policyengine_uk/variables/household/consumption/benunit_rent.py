from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import (
    recorded_personal_rent,
    rent_multiplier,
)


class benunit_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Rent"
    documentation = (
        "Rent that members of this family are liable for: the family's share "
        "of the household's rent, plus anything its members pay the "
        "householder as boarders or lodgers. Housing Benefit uses this total "
        "for the whole year and assumes equal liability within the family "
        "unless individual amounts are given. Enter personal_rent for each "
        "liable adult for unequal shares. If shares change, calculate each "
        "spell separately using annualised rents and weight by weeks. The "
        "contributed change to rents is included, unless this rent is "
        "supplied or a reform gives it another formula. Both of those give the "
        "rent before that change, so such a formula must not start from "
        "personal_rent or from this formula, whose results are raised already."
    )
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        recorded = recorded_personal_rent(benunit.members, period)
        return benunit.sum(recorded) * rent_multiplier(benunit, period)
