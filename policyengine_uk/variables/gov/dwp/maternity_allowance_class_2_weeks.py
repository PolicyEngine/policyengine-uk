from policyengine_uk.model_api import *


class maternity_allowance_class_2_weeks(Variable):
    label = "Weeks with qualifying Class 2 contributions"
    entity = Person
    definition_period = YEAR
    value_type = int
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/2000/688/regulation/3"
    documentation = "Number of weeks with paid or treated-as-paid Class 2 contributions in the 66-week test period. Supply zero for registered self-employment with no qualifying contributions. A negative value denotes missing information."
