from policyengine_uk.model_api import *


class car_first_registration_date(Variable):
    value_type = date
    entity = Person
    definition_period = YEAR
    label = "First registration date of the car kept by this person"
    documentation = (
        "Assumes a licence for the whole year. Leave it out for a car kept "
        "off the road. If the car was sold or taken off the road during the "
        "year, enter the duty paid in car_vehicle_excise_duty."
    )
    unit = "date"
    default_value = date(9999, 1, 1)
