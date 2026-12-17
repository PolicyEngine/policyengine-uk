from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_lpa_non_spirits_below_3_5_draught(Variable):
    value_type = float
    entity = Firm
    label = (
        "Litres of alcohol in alcoholic products other than spirits below 3.5%, draught"
    )
    documentation = (
        "Litres of alcohol in alcoholic products other than spirits of an "
        "alcoholic strength above 1.2% and below 3.5% that are qualifying "
        "draught products (in a container of at least 20 litres that "
        "connects to a pressurised gas or pump dispensing system, or being "
        "taken to a place in the UK to be put into one, other than UK "
        "products made without a s.82 approval, s.51), on which alcohol "
        "duty is charged in the year at the "
        "gov.hmrc.alcohol_duty.rates.draught_low rate (Sch. 8), less small "
        "producer relief where it applies. Only quantities the firm itself "
        "releases for consumption at the excise duty point, as producer, "
        "importer or warehousekeeper, count; wholesalers and retailers "
        "supply 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/51",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/8",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/9",
    )
