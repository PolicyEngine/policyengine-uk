from policyengine_uk.model_api import *


class car_is_qualifying_taxi(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Car qualifies for the zero-emission-capable taxi VED higher rate exemption"
    documentation = (
        "Defaults to false. Enter true for a qualifying zero-emission-capable "
        "taxi to remove the higher rate from April 2019. Ordinary duty can "
        "still apply."
    )
    reference = "https://www.legislation.gov.uk/uksi/2019/1071"
