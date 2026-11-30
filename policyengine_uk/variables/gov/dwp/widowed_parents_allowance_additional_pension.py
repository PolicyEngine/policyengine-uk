from policyengine_uk.model_api import *


class widowed_parents_allowance_additional_pension(Variable):
    value_type = float
    entity = Person
    label = "Additional pension included in Widowed Parent’s Allowance"
    documentation = (
        "Annual additional pension included in the person's Widowed Parent’s "
        "Allowance. Supply this component alongside the full allowance. "
        "Carer Support Payment reduces its award by the rest of the allowance."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"
