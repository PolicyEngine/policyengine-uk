from policyengine_uk.model_api import *


class family_rent(Variable):
    value_type = float
    entity = BenUnit
    label = "Gross rent for the family"
    documentation = (
        "Sum of the rent liabilities of family members, including rent they "
        "pay to the householder as boarders or lodgers."
    )
    definition_period = YEAR
    unit = GBP

    adds = ["personal_rent"]
