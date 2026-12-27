from policyengine_uk.model_api import *


class CarVedReduction(Enum):
    UNKNOWN = "Not specified"
    YES = "Eligible for half rate"
    NO = "Not eligible for half rate"


class car_ved_reduction(Variable):
    value_type = Enum
    possible_values = CarVedReduction
    default_value = CarVedReduction.UNKNOWN
    entity = Person
    definition_period = YEAR
    label = "Car qualifies for the 50% vehicle excise duty reduction"
    documentation = (
        "Enter YES for the one qualifying car registered and used for a "
        "standard mobility PIP or Adult Disability Payment recipient, including "
        "permitted nominees. Enter NO for other cars. If omitted, full duty "
        "applies unless someone in the household has, or may have, standard "
        "mobility. The previous calculation then applies (zero before 2024). "
        "That covers anyone with a STANDARD category, and anyone whose PIP or "
        "Adult Disability Payment for the year is above zero and differs from "
        "its daily living part. So an enhanced amount without a category counts, and so does a "
        "total entered without its daily living part. The one exception is an "
        "ENHANCED category with a mobility amount within a tenth of the "
        "enhanced rate. "
        "This answer covers the whole year. For part-year changes enter the "
        "actual duty in car_vehicle_excise_duty."
    )
    reference = "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1/paragraph/1ZA"
