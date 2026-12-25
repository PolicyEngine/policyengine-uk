from policyengine_uk.model_api import *


class pip_at_reassessment_weekly(Variable):
    value_type = float
    entity = Person
    label = "Weekly PIP award at DLA reassessment"
    definition_period = YEAR
    unit = GBP
    default_value = -1
    documentation = (
        "Enter the combined weekly daily living and mobility award in pounds "
        "at reassessment in each tax year of the payment. If omitted (-1), "
        "the calculation uses annual PIP divided by 52. This assumes a full "
        "year at the original rate and can understate the payment after an "
        "April increase or overstate it for part-year receipts."
    )
    reference = "https://www.legislation.gov.uk/nisr/2016/250/regulation/8"
