from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_lpa_8_5_to_22(Variable):
    value_type = float
    entity = Firm
    label = "Litres of alcohol in products from 8.5% to 22%"
    documentation = (
        "Litres of alcohol in alcoholic products of an alcoholic strength "
        "of at least 8.5% and not above 22%, charged in the year at the "
        "gov.hmrc.alcohol_duty.rates.high rate (Finance (No. 2) Act 2023 "
        "Sch. 7). Wine from 11.5% to 14.5% goes in "
        "firm_alcohol_wine_easement_litres and "
        "firm_alcohol_wine_easement_lpa instead in any year that the "
        "easement covers. Only quantities the firm itself releases for "
        "consumption at the excise duty point, as producer, importer or "
        "warehousekeeper, count; wholesalers and retailers supply 0. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/ukpga/2023/30/schedule/7",)
