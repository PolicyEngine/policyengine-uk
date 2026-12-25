from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelChoice, SchoolTravelFact


class school_travel_compulsory_school_age(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelFact
    default_value = SchoolTravelFact.UNKNOWN
    entity = Person
    label = "School travel compulsory school age"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = (
        "YES, NO, UNKNOWN; certified status at the explicit assessment date. An "
        "answer that the verified date of birth rules out on that date is "
        "invalid. For a child who turns 16 in August or September, the school's "
        "term dates decide which June they can leave in, so either answer "
        "stands between those two dates."
    )

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelFact.UNKNOWN)
