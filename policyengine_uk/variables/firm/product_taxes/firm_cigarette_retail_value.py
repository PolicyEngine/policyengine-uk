from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_cigarette_retail_value(Variable):
    label = "Retail price value of the cigarettes the firm releases for consumption"
    documentation = (
        "Total retail price of the cigarettes in firm_cigarette_sticks: for "
        "each, the higher of the recommended retail price and any price "
        "shown on the packet when duty is charged (Tobacco Products Duty "
        "Act 1979 s.5). The 16.5% ad valorem element of the cigarette rate "
        "applies to it. Only cigarettes the firm itself releases for "
        "consumption count; wholesalers and retailers supply 0. Defaults "
        "to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1979/7/section/5"
