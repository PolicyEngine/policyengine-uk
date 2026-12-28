from policyengine_uk.model_api import *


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
        "spell separately using annualised rents and weight by weeks."
    )
    definition_period = YEAR
    unit = GBP
    adds = ["personal_rent"]
