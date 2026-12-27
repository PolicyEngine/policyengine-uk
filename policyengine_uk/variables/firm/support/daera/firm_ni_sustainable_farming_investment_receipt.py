from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_sustainable_farming_investment_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Sustainable Farming Investment Scheme grants received by the firm"
    documentation = (
        "Grants under Northern Ireland's Sustainable Farming Investment "
        "Scheme paid in the year. DAERA pays them from Exchequer funds (the "
        "devolved budget). The grant is 40% of the reference price of "
        "approved items, at most £25,000 per farm business across the scheme, "
        "but selection is by application round, so the firm supplies the "
        "grant. Grant-funded spending may reduce capital allowances; that is "
        "not modelled. This is an amount supplied, not a computed rule: the "
        "firm enters the amount it received, and nothing is calculated. It is "
        "not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/articles/sap-payment-schemes"
