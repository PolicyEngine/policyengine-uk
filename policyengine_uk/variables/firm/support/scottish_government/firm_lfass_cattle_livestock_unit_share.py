from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_lfass_cattle_livestock_unit_share(Variable):
    value_type = float
    entity = Firm
    label = "Cattle share of the firm's historic livestock units for LFASS"
    documentation = (
        "The share of the firm's historic livestock units that are cattle, "
        "from 0 to 1, which sets the enterprise mix multiplier of Scotland's "
        "Less Favoured Area Support Scheme. Read by firm_lfass_receipt. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    reference = "https://www.ruralpayments.org/topics/all-schemes/lfass/less-favoured-area-support-scheme-full-guidance/"
