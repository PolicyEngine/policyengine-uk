from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_wine_easement_litres(Variable):
    value_type = float
    entity = Firm
    label = "Litres of wine from 11.5% to 14.5%"
    documentation = (
        "Litres of product (not of alcohol) of wine of an alcoholic "
        "strength of at least 11.5% and not above 14.5%. While the easement "
        "in Finance (No. 2) Act 2023 s.115 ran (1 August 2023 to 31 January "
        "2025), such wine is charged as if of 12.5% strength, at the "
        "gov.hmrc.alcohol_duty.rates.high rate. Supply "
        "firm_alcohol_wine_easement_lpa for the same wine. In 2024-25 "
        "supply both inputs: the litres are charged to 31 January 2025 and "
        "the litres of alcohol after it. Supplying one without the other "
        "raises an error in a year that charges the missing one. Only "
        "quantities the firm itself releases for consumption at the excise "
        "duty point, as producer, importer or warehousekeeper, count; "
        "wholesalers and retailers supply 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/ukpga/2023/30/section/115",)
