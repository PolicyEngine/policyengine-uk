from policyengine_uk.model_api import *


class car_is_motor_caravan(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    label = "Car is a motor caravan"
    documentation = (
        "Defaults to false. Enter true if the approval certificate identifies "
        "the vehicle as a motor caravan, whether or not it gives a CO2 figure. "
        "If first registered in the UK or abroad on or after 12 March 2020, it "
        "pays the general rate, so supply car_engine_size in cc, or ELECTRIC in "
        "car_fuel_type. One registered earlier is charged like any other car."
    )
    reference = "https://www.legislation.gov.uk/ukpga/2020/14/section/86"
