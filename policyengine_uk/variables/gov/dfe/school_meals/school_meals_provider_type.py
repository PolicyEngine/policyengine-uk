from policyengine_uk.model_api import *


class SchoolMealsProviderType(Enum):
    MAINTAINED_SCHOOL = "Community, foundation or voluntary school, including community or foundation special school"
    PUPIL_REFERRAL_UNIT = "Pupil referral unit"
    ACADEMY_SCHOOL = "Academy school"
    ALTERNATIVE_PROVISION_ACADEMY = "Alternative provision Academy"
    CITY_TECHNOLOGY_COLLEGE = "City technology college"
    CITY_COLLEGE_FOR_TECHNOLOGY_OF_ARTS = "City college for the technology of the arts"
    MAINTAINED_NURSERY_SCHOOL = "Maintained nursery school"
    SIXTEEN_TO_NINETEEN_ACADEMY = "16 to 19 Academy"
    OTHER = "Other provider"
    UNKNOWN = "Unknown provider"


class school_meals_provider_type(Variable):
    """Legal provider category of the school assessed for free school lunches."""

    value_type = Enum
    possible_values = SchoolMealsProviderType
    default_value = SchoolMealsProviderType.UNKNOWN
    entity = Person
    definition_period = MONTH
    label = "Provider type of the school assessed for free school lunches"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/56/section/512ZB",
        "https://www.legislation.gov.uk/ukpga/1996/56/section/512B",
    )
    set_input = set_input_dispatch_by_period
