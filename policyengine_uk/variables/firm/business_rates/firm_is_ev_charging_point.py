from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_ev_charging_point(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's property is an electric vehicle charging point"
    documentation = (
        "Whether the firm's property is separately rated and consists "
        "wholly or mainly of electric vehicle charging points and their "
        "bays, open to customers (in England, classed by the Valuation "
        "Office under special category code 718; electric-only forecourts "
        "qualify). Bays inside a larger property do not count. Applies to "
        "all the firm's properties."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.gov.uk/government/publications/business-rates-electric-vehicle-charging-points-relief-local-authority-guidance/business-rates-electric-vehicle-charging-points-relief-local-authority-guidance",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )
