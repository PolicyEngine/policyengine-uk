from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_lpa_above_22(Variable):
    value_type = float
    entity = Firm
    label = "Litres of alcohol in products above 22%"
    documentation = (
        "Litres of alcohol in alcoholic products of an alcoholic strength "
        "above 22%, charged in the year at the "
        "gov.hmrc.alcohol_duty.rates.spirits rate (Finance (No. 2) Act 2023 "
        "Sch. 7). Only quantities the firm itself releases for consumption "
        "at the excise duty point, as producer, importer or "
        "warehousekeeper, count; wholesalers and retailers supply 0. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/ukpga/2023/30/schedule/7",)
