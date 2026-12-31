from policyengine_uk.model_api import *


class car_is_used_import(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = YEAR
    label = "Car qualifies as a used import for vehicle excise duty"
    documentation = (
        "Enter true only if the car was first registered abroad more than "
        "six months before UK registration and had travelled more than "
        "6,000 km under its own power before UK registration. Enter the "
        "foreign registration date in car_first_registration_date. This entry "
        "carries into later years. Enter false when replacing the import "
        "with a new UK car."
    )
    reference = "https://www.legislation.gov.uk/ukpga/1994/22/section/62"
