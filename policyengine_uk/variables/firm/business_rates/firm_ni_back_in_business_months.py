from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_ni_back_in_business_months(Variable):
    value_type = int
    entity = Firm
    label = "Months of the year in Northern Ireland Back in Business"
    documentation = (
        "Months of the year (0 to 12) in which the firm's Northern Ireland "
        "property gets the Back in Business discount: 24 months from "
        "occupying a property last used for retail and empty for 12 months "
        "or more, under an application made while the scheme was open. "
        "Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    reference = "https://www.finance-ni.gov.uk/news/back-business-rate-relief-scheme-extended-applications"
