from policyengine_uk.model_api import *


class maternity_allowance_average_weekly_earnings(Variable):
    label = "Assessed average weekly earnings"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/2000/688/regulation/6"
    documentation = "Average assessable earnings in pounds per week for the statutory 13 weeks. Include any deemed self-employment earnings in this amount. A negative value denotes missing information."
