from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_farming_with_nature_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Farming with Nature payments received by the firm, other than the Transition Scheme"
    documentation = (
        "Agreement payments under the Higher, Landscape Projects and "
        "Protected Habitats strands of Northern Ireland's Farming with Nature "
        "scheme paid in the year. The Transition Scheme is computed in "
        "firm_ni_farming_with_nature_transition_receipt, so its payments must "
        "never be entered here, in any year, even when the money arrives "
        "later. DAERA pays these strands from Exchequer funds (the devolved "
        "budget). Entry is by application windows and agreements, and "
        "Landscape Projects pay costs incurred. This is an amount supplied, "
        "not a computed rule: the firm enters the amount it received, and "
        "nothing is calculated. It is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.daera-ni.gov.uk/articles/sap-payment-schemes"
