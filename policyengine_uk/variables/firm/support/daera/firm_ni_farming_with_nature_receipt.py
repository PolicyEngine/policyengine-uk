from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_farming_with_nature_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Farming with Nature payments received by the firm"
    documentation = (
        "Agreement payments under Northern Ireland's Farming with Nature "
        "scheme (Transition, Higher, Landscape Projects and Protected "
        "Habitats strands) paid in the year. DAERA pays them from Exchequer "
        "funds (the devolved budget). Entry is by application windows and "
        "agreements, and Landscape Projects pay costs incurred. This is an "
        "amount supplied, not a computed rule: the firm enters the amount it "
        "received, and nothing is calculated. It is not netted off any tax. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/articles/sap-payment-schemes"
