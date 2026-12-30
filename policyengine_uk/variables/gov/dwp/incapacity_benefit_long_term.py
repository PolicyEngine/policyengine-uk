from policyengine_uk.model_api import *


class incapacity_benefit_long_term(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    default_value = -1
    label = "Long-term Incapacity Benefit status for Income Support"
    documentation = (
        "Enter 1 for long-term or 0 for short-term Incapacity Benefit for "
        "the year. If unknown (-1), Income Support keeps the previous means "
        "test where the disability premium depends on this distinction. "
        "For a change of status, model the periods separately."
    )
    reference = "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/12"
