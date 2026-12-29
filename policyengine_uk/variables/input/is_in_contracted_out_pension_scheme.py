from policyengine_uk.model_api import *


class is_in_contracted_out_pension_scheme(Variable):
    label = "Member of a salary-related contracted-out pension scheme"
    documentation = (
        "All Class 1 pay qualifies for salary-related contracting out while "
        "below State Pension age. Only used for 2015–16."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/1993/48/section/41/2015-04-06"
