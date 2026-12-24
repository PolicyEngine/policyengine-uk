from policyengine_uk.model_api import *


class is_barred_from_carer_support_payment_by_education(Variable):
    value_type = bool
    entity = Person
    label = "Barred from Carer Support Payment by education or training"
    documentation = (
        "Whether regulation 13 of the Carer Support Payment Regulations bars "
        "this person. Set it to true for someone under 20 who takes a "
        "full-time course that is not advanced education (more than 21 hours a "
        "week in term time of tuition, practical work, supervised study and "
        "exams), who is provided with appropriate full-time education in "
        "England that is not advanced, or who takes approved training such as "
        "No One Left Behind. "
        "Leave it false where an employer provides the course or training "
        "through the person's job, or where an exception in paragraph (2) "
        "applies: the person is without parental support, as paragraph (3) "
        "defines it; gets Disability Living Allowance, Child Disability "
        "Payment, Adult Disability Payment or Personal Independence Payment "
        "and was found or treated as having limited capability for work before "
        "the education started; is responsible for a child or qualifying "
        "young person; is single and fosters a child; or has a partner who is "
        "not in education or to whom one of those exceptions applies. The "
        "model does not work this out from age, current_education or the other "
        "education inputs, which do not hold the hours or the exceptions. It "
        "ignores the input from age 20. A course of 21 hours or more a week "
        "also counts as full-time education for Carer's Allowance, so set "
        "is_in_full_time_education_for_carers_allowance as well: the "
        "Universal Credit carer element reads it. The input holds for the "
        "whole year. An earlier year's value may carry forward, so update it "
        "when the course ends."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    default_value = False
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/13"
