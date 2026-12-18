from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_uk_ets_free_allocation(Variable):
    value_type = float
    entity = Firm
    label = "UK ETS allowances allocated to the firm free of charge"
    documentation = (
        "Allowances, one per tonne of carbon dioxide equivalent, allocated to "
        "the firm free of charge for the year under the UK Emissions Trading "
        "Scheme (Greenhouse Gas Emissions Trading Scheme Order 2020 arts. 34A "
        "to 34HA). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "tonne CO2e"
    reference = "https://www.legislation.gov.uk/uksi/2020/1265/article/34A"
