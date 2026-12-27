from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_depot_charging_approved_cost(Variable):
    value_type = float
    entity = Firm
    label = "Approved Depot Charging Scheme project cost"
    documentation = (
        "Eligible chargepoint and civil works cost at the firm's UK depots "
        "for battery-electric vans, HGVs or coaches, as approved under the "
        "Depot Charging Scheme for projects implemented in the year. Enter "
        "only cost in an approved application. Read by "
        "firm_depot_charging_scheme_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.find-government-grants.service.gov.uk/grants/depot-charging-scheme-1"
