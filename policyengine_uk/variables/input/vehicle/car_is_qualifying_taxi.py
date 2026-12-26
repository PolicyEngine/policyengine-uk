from policyengine_uk.model_api import *


class car_is_qualifying_taxi(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Car qualifies for the zero-emission-capable taxi VED higher rate exemption"
    reference = "https://www.legislation.gov.uk/uksi/2019/1071"
