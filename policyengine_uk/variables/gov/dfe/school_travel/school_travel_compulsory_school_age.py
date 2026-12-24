from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelFact


class school_travel_compulsory_school_age(Variable):
    value_type = Enum
    possible_values = SchoolTravelFact
    default_value = SchoolTravelFact.UNKNOWN
    entity = Person
    label = "School travel compulsory school age"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = (
        "YES, NO, UNKNOWN; certified status at the explicit assessment date. YES "
        "is invalid below five and from 17, and NO is invalid from six to 14, "
        "because the verified date of birth rules them out."
    )

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelFact.UNKNOWN)
