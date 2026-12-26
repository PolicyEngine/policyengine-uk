from policyengine_uk.model_api import *


class car_has_no_emissions_certificate(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    label = "Car has no certified CO2 emissions figure"
    documentation = (
        "Defaults to false, assuming a certified figure for cars registered "
        "from March 2001. Enter true if the car was never given an official "
        "CO2 figure. Supply car_engine_size in cc to calculate duty. "
        "For a certified zero, leave this false and enter zero in car_co2_emissions."
    )
    reference = "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1"
