from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelChoice, SchoolTravelFact


class school_travel_nearer_school_arrangements(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelFact
    default_value = SchoolTravelFact.UNKNOWN
    entity = Person
    label = "School travel nearer school arrangements"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "YES, NO, UNKNOWN; suitable nearer qualifying-school arrangements under relevant Schedule condition; distinct from physical school count."

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelFact.UNKNOWN)
