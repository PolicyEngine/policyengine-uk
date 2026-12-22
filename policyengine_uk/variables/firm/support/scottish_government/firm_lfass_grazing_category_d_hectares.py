from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_lfass_grazing_category_d_hectares(Variable):
    value_type = float
    entity = Firm
    label = "LFASS eligible hectares in grazing category D"
    documentation = (
        "Eligible Less Favoured Area hectares of grazing category D the firm "
        "claims under Scotland's Less Favoured Area Support Scheme in the "
        "scheme (calendar) year, after the stocking-density restriction "
        "(eligible hectares scaled down if historic stocking is above 1.4 "
        "livestock units per hectare or below the category minimum). Read "
        "by firm_lfass_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = "https://www.ruralpayments.org/topics/all-schemes/lfass/less-favoured-area-support-scheme-full-guidance/"
