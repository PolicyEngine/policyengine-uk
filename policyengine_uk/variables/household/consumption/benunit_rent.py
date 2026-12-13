from policyengine_uk.model_api import *


class benunit_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Rent"
    documentation = (
        "Gross rent attributed to the survey benefit unit. It includes the "
        "unit's share of household rent and any board or lodging payments "
        "by its members. The attributed amount can include rent owed by "
        "someone outside the claimant's family or a fallback allocation "
        "when no liability is identified."
    )
    definition_period = YEAR
    unit = GBP
    adds = ["personal_rent"]
