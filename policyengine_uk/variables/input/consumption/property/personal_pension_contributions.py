from policyengine_uk.model_api import *


class personal_pension_contributions(Variable):
    label = "personal pension contributions"
    documentation = (
        "Enter the amount credited to the personal pension, including relief "
        "reclaimed by the provider. At 20% relief, enter £250 for a £200 member "
        "payment."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.average_earnings"
