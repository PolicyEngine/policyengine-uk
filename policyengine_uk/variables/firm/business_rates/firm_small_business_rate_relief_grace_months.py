from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_small_business_rate_relief_grace_months(Variable):
    value_type = int
    entity = Firm
    label = "Months of the year in the small business rate relief grace period"
    documentation = (
        "Months of the year (0 to 12) in which a firm in England keeps "
        "small business rate relief on its main property after taking on "
        "another property that would otherwise end it: 12 months from "
        "taking on the property if it did so before 27 November 2025, 36 "
        "months if on or after that date. The firm works out the months "
        "from those periods. Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    reference = (
        "https://www.gov.uk/apply-for-business-rate-relief/small-business-rate-relief"
    )
