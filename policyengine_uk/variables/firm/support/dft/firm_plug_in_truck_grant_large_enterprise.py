from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_plug_in_truck_grant_large_enterprise(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a large enterprise for the plug-in truck grant"
    documentation = "Whether the firm is not a small or medium-sized enterprise under the EU definition the zero emission vehicle grant portal applies in Northern Ireland. It matters only for firms in Northern Ireland (firm_region), where large enterprises get a lower cost share on trucks over 12 tonnes. Read by firm_plug_in_truck_grant_receipt. Defaults to false."
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = "https://www.gov.uk/plug-in-vehicle-grants/trucks"
