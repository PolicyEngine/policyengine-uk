from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_concessionary_young_16_to_21_fares(Variable):
    value_type = float
    entity = Firm
    label = "Adult single fares on Scottish young persons concessionary journeys, age 16 to 21"
    documentation = "Sum, over the concessionary journeys made on the firm's services in the year by eligible young persons aged 16 to 21 in Scotland, of the adult single fare for each journey. Read by firm_scotland_concessionary_travel_income. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2021/175/article/12"
