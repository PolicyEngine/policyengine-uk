from policyengine_uk.model_api import *


class ChildcareGrantAcademicYearStart(Enum):
    JANUARY = "1 January"
    APRIL = "1 April"
    JULY = "1 July"
    SEPTEMBER = "1 September"


class childcare_grant_academic_year_start(Variable):
    value_type = Enum
    possible_values = ChildcareGrantAcademicYearStart
    default_value = ChildcareGrantAcademicYearStart.SEPTEMBER
    entity = Person
    label = "Start of the academic year for Childcare Grant"
    documentation = (
        "The date in the model year on which the student's academic year "
        "begins. The law uses four dates: 1 January for a course year that "
        "starts from January to March, 1 April for April to June, 1 July for "
        "July, and 1 September for August to December, the default. The "
        "date decides whether the exclusion of nannies applies."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    reference = "https://www.legislation.gov.uk/uksi/2026/130/regulation/2"
