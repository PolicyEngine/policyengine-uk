from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_sdil_litres_lower_rate(Variable):
    label = "Soft drinks levy litres at the lower rate"
    documentation = "Litres of chargeable soft drinks with at least 5 but less than 8 grams of sugar per 100 millilitres that the firm packages or imports in the year (Finance Act 2017 s.30). Leave out exempt soft drinks (s.30): milk-based drinks with at least 75ml of milk per 100ml, milk substitute drinks, alcohol substitute drinks and other specified drinks. Leave out litres later exported, lost or destroyed, for which the levy is credited (s.39); firm_sdil_credit values them. Defaults to 0."
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    reference = "https://www.legislation.gov.uk/ukpga/2017/10/section/30"
