from policyengine_uk.model_api import *


class maternity_allowance_class_2_average_weekly_rate(Variable):
    label = "Average standard rate for Class 2 weeks"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    default_value = -1
    reference = "https://www.legislation.gov.uk/uksi/2000/688/regulation/3"
    documentation = "Average statutory maternity pay standard rate in pounds per week in the qualifying Class 2 weeks, using the rate in force on the last day of each week. If omitted, the calculation uses the payment year standard rate."
