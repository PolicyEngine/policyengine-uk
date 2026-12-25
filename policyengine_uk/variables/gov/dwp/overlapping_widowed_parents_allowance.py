from policyengine_uk.model_api import *


class overlapping_widowed_parents_allowance(Variable):
    value_type = float
    entity = Person
    label = "Widowed Parent's Allowance that overlaps with other benefits"
    documentation = (
        "Widowed Parent's Allowance without its additional pension, where that "
        "is entered (`widowed_parents_allowance_additional_pension`)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
    )

    def formula(person, period, parameters):
        additional = person("widowed_parents_allowance_additional_pension", period)
        return max_(
            person("widowed_parents_allowance", period) - max_(additional, 0), 0
        )
