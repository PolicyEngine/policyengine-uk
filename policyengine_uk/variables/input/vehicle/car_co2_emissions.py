from policyengine_uk.model_api import *


class car_co2_emissions(Variable):
    value_type = float
    # Missing emissions must not certify a zero-emission car.
    default_value = -1
    entity = Person
    definition_period = YEAR
    label = "Car CO2 emissions in grams per kilometre"
    documentation = (
        "Missing emissions use the lowest band without establishing zero "
        "emissions. Enter zero for a certified zero on the CO2 schedules. "
        "Electric fuel already establishes zero emissions. If no official "
        "figure was ever issued, set car_has_no_emissions_certificate to true."
    )
    unit = "g/km"
    quantity_type = STOCK
