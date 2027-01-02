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
        "applies unless the award entries show that someone in the household "
        "has, or may have, standard mobility. The previous calculation then "
        "applies, except that a qualifying used import uses its actual vehicle "
        "class and ordinary rate in its first rate year. With an unanswered "
        "standard award, duty remains zero before 2024 even for such imports. "
        "Historic vehicles remain exempt in either case. "
        "If another person's category hid the driver's standard points and that "
        "calculation would not apply, the driver's car is assumed to qualify if it "
        "is the only car in the household. Enter YES or NO to settle its actual use. "
        "A new limit to standard mobility at pension age alone does not trigger "
        "the previous calculation. Otherwise it covers a STANDARD category for this year or an earlier "
        "one, or mobility points at that level, unless the category is ENHANCED "
        "now. In Scotland a mobility category of NONE entered for the person ends "
        "the effect of their points for the same or an earlier year. For the "
        "sole-car assumption, an entered PIP or Adult Disability "
        "Payment mobility category, including NONE, supersedes that person's "
        "points for the same or an earlier year. Enter zero points to "
        "record an assessment with no entitlement. "
        "It also covers anyone with a mobility amount for the year, or a PIP or "
        "Adult Disability Payment total that differs from its daily living part. "
        "So an enhanced amount without a category counts, and so does a total "
        "entered without its daily living part. The one exception is an ENHANCED "
        "category with a mobility amount within a tenth of the enhanced rate, or "
        "a total that leaves that rate for the payable weeks after daily living. "
        "This answer covers the whole year. For part-year changes enter the "
        "actual duty in car_vehicle_excise_duty."
    )
    reference = "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1/paragraph/1ZA"
