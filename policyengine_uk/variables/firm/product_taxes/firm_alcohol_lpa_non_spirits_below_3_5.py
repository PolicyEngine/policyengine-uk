from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_lpa_non_spirits_below_3_5(Variable):
    value_type = float
    entity = Firm
    label = "Litres of alcohol in alcoholic products other than spirits below 3.5%, not draught"
    documentation = (
        "Litres of alcohol in alcoholic products other than spirits of an "
        "alcoholic strength above 1.2% and below 3.5%, other than "
        "qualifying draught products, on which alcohol duty is charged in "
        "the year at the gov.hmrc.alcohol_duty.rates.low rate (Finance (No. "
        "2) Act 2023 Sch. 7), less small producer relief where it applies. "
        "Products on which the firm elects the full rates under s.50(2) go "
        "here. Only quantities the firm itself releases for consumption at "
        "the excise duty point, as producer, importer or warehousekeeper, "
        "count; wholesalers and retailers supply 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/7",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/9",
    )
