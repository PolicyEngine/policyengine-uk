from policyengine_uk.model_api import *


class widowed_parents_allowance_additional_pension(Variable):
    value_type = float
    entity = Person
    label = "Additional pension included in Widowed Parent's Allowance"
    documentation = (
        "The annual additional pension component already included in the "
        "person's total Widowed Parent's Allowance. Social Security Scotland "
        "excludes this component when reducing Carer Support Payment for "
        "overlapping benefits."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
