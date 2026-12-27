from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_improvement_relief_months(Variable):
    value_type = int
    entity = Firm
    label = "Months of the year in improvement relief"
    documentation = (
        "Months of the year (0 to 12) in which the firm's improvement "
        "relief runs: the 12 months from completion of the works in England "
        "and Wales, during which the firm must stay in occupation, or the "
        "12 months from the increase in rateable value in Scotland. Default "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.gov.uk/apply-for-business-rate-relief/improvement-relief",
    )
