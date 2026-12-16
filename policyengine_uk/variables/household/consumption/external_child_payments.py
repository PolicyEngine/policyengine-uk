from policyengine_uk.model_api import *


class external_child_payments(Variable):
    label = "Parental contributions to students living away from home"
    documentation = (
        "Annual payments the household makes to its children studying away "
        "from home. HBAI deducts the payments from the paying household's income."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
