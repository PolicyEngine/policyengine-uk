from policyengine_uk.model_api import *


class tax_free_childcare_self_employment_start_up_period(Variable):
    value_type = bool
    entity = Person
    label = "in a self-employment start-up period for Tax-Free Childcare"
    documentation = (
        "Whether this self-employed person is excused the minimum income test: "
        "in the 12 months after they start a trade, and for the three "
        "declarations that follow. It applies only to the year it is entered "
        "for. Enter it again for the next year if that time runs into it."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/uksi/2015/448/regulation/11"
