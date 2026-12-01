from policyengine_uk.model_api import *


class carer_support_payment_overlapping_widowed_parents_allowance(Variable):
    value_type = float
    entity = Person
    label = "Widowed Parent's Allowance that overlaps with Carer Support Payment"
    documentation = (
        "The annual Widowed Parent's Allowance minus any supplied additional "
        "pension included in it, floored at zero. Supply the additional-pension "
        "component whenever it is included in the reported award. "
        "An omitted component is treated as zero."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"

    def formula(person, period, parameters):
        allowance = person("widowed_parents_allowance", period)
        additional_pension = person(
            "widowed_parents_allowance_additional_pension", period
        )
        return max_(allowance - additional_pension, 0)
