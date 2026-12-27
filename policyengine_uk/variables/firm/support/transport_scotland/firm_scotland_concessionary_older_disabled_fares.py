from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_concessionary_older_disabled_fares(Variable):
    value_type = float
    entity = Firm
    label = "Adult single fares on Scottish older and disabled concessionary journeys"
    documentation = "Sum, over the concessionary journeys made on the firm's services in the year by holders of the Scottish older and disabled persons travel card, of the adult single fare for each journey. Read by firm_scotland_concessionary_travel_income. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2026/159/made"
