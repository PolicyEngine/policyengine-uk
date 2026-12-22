from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_in_city_of_london(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is in the City of London"
    documentation = (
        "Whether the firm's property is in the City of London, whose Common "
        "Council adds a premium to the national business rates multipliers "
        "(gov.hmrc.business_rates.city_of_london_premium). Applies only where "
        "firm_region is London, and covers all the firm's properties. "
        "Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = "https://www.cityoflondon.gov.uk/services/business-rates/how-your-bill-is-calculated"
