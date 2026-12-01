from policyengine_uk.model_api import *


class smi_first_weekly_calculation_date(Variable):
    value_type = date
    entity = BenUnit
    definition_period = YEAR
    unit = "date"
    default_value = date(9999, 1, 1)
    label = "First weekly calculation date for Support for Mortgage Interest"
    documentation = (
        "Supply the calculation date for the first payable benefit week "
        "on Pension Credit or a legacy benefit after any wait. The model uses "
        "that date and subsequent weekly dates while the benefit remains payable."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11/2026-04-06",
    )
