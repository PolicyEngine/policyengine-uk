from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_alcohol_wine_easement_lpa(Variable):
    value_type = float
    entity = Firm
    label = "Litres of alcohol in wine from 11.5% to 14.5%"
    documentation = (
        "Litres of alcohol, at its actual strength, in the wine whose "
        "product litres are firm_alcohol_wine_easement_litres. It is "
        "charged at the gov.hmrc.alcohol_duty.rates.high rate for the part "
        "of the year after the s.115 easement ended on 31 January 2025. In "
        "2024-25 supply both inputs: the litres are charged to 31 January "
        "2025 and the litres of alcohol after it. Supplying one without the "
        "other raises an error in a year that charges the missing one. Only "
        "quantities the firm itself releases for consumption at the excise "
        "duty point, as producer, importer or warehousekeeper, count; "
        "wholesalers and retailers supply 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/115",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/7",
    )
