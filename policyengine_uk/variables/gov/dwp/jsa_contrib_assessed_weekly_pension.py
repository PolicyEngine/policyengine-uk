from policyengine_uk.model_api import *


class jsa_contrib_assessed_weekly_pension(Variable):
    value_type = float
    entity = Person
    label = "Assessed weekly pension for contribution-based Jobseeker's Allowance"
    documentation = (
        "Penny-precision weekly qualifying own pension, Pension Protection "
        "Fund or Financial Assistance Scheme payments, excluding death and "
        "survivor payments. This is a weekly amount supplied for the model "
        "year, not annual pension income."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    default_value = 0
