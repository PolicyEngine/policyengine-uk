from policyengine_uk.model_api import *


class firm_bank_surcharge_net_transferred_gains(Variable):
    value_type = float
    entity = Firm
    label = "Firm gains transferred out less gains transferred in, bank surcharge"
    documentation = (
        "For a banking company, the chargeable gains of the year transferred "
        "out to non-banking group companies less those transferred in from "
        "them by election under TCGA 1992 s.171A. Surcharge profits add the "
        "first and take off the second (CTA 2010 s.269DD), so the amount may "
        "be negative. Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/269DD"
