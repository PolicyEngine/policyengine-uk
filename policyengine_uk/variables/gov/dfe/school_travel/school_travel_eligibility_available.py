from policyengine_uk.model_api import *


class school_travel_eligibility_available(Variable):
    value_type = bool
    entity = Person
    label = "Whether school travel eligibility is determined in the supported component"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"

    def formula(person, period, parameters):
        status = person("school_travel_eligibility_status", period.this_year)
        values = status.possible_values
        return (status == values.ELIGIBLE_IN_SUPPORTED_COMPONENT) | (
            status == values.NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT
        )
