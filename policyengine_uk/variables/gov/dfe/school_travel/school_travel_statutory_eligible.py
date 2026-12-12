from policyengine_uk.model_api import *


class school_travel_statutory_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Whether the child meets a supported statutory school travel category"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = (
        "Read with school_travel_eligibility_available and "
        "school_travel_eligibility_status. False alone does not distinguish "
        "a negative determination from missing, invalid or unsupported facts. "
        "This is a category indicator, not a final provision or cash award."
    )

    def formula(person, period, parameters):
        status = person("school_travel_eligibility_status", period.this_year)
        return status == status.possible_values.ELIGIBLE_IN_SUPPORTED_COMPONENT
