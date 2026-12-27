from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_agri_environment_climate_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Agri-Environment Climate Scheme payments received by the firm"
    documentation = (
        "Scotland's Agri-Environment Climate Scheme (Tier 3): contracted "
        "annual management payments and approved capital claims paid in the "
        "year. The Scottish Government pays them from Exchequer funds (the "
        "devolved budget). Entry is competitive and scored, and each of over "
        "50 options has its own rate. This is an amount supplied, not a "
        "computed rule: the firm enters the amount it received, and nothing "
        "is calculated. It is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.ruralpayments.org/topics/all-schemes/agri-environment-climate-scheme/"
