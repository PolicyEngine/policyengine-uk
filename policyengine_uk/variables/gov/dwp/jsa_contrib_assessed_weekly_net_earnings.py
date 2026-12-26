from policyengine_uk.model_api import *


class jsa_contrib_assessed_weekly_net_earnings(Variable):
    value_type = float
    entity = Person
    label = "Assessed weekly net earnings for contribution-based Jobseeker's Allowance"
    documentation = (
        "Penny-precision weekly net earnings after assessed tax, National "
        "Insurance and qualifying pension-contribution deductions, before "
        "the ordinary earnings disregard. This is a weekly amount supplied "
        "for the model year, not annual earnings."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    default_value = 0
