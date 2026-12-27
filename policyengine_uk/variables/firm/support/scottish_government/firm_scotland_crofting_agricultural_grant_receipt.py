from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_crofting_agricultural_grant_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Crofting Agricultural Grant Scheme grants received by the firm"
    documentation = (
        "Scotland's Crofting Agricultural Grant Scheme capital grants paid in "
        "the year. The Scottish Government pays them from Exchequer funds "
        "(the devolved budget). Entry is competitive and scored, and grant "
        "rates of 40% to 90% of approved cost (capped at £25,000 per crofter "
        "or £125,000 per group in any two years) apply only to approved "
        "projects. Grant-funded spending may reduce capital allowances; that "
        "is not modelled. This is an amount supplied, not a computed rule: "
        "the firm enters the amount it received, and nothing is calculated. "
        "It is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.ruralpayments.org/topics/all-schemes/crofting-agricultural-grant-scheme/"
