from policyengine_uk.model_api import *


class firm_bank_surcharge_loss_relief_added_back(Variable):
    value_type = float
    entity = Firm
    label = "Firm loss relief added back to bank surcharge profits"
    documentation = (
        "For a banking company, the relief used this year that its surcharge "
        "profits add back: losses, deficits, management expenses and capital "
        "losses carried forward from periods that ended before 1 January 2016 "
        "or in which it was not a banking company (CTA 2010 s.269DC), and "
        "capital losses transferred in from a non-banking group company "
        "(s.269DCA). Leave out group relief, which is in "
        "firm_non_banking_group_relief_claimed. Amount supplied. The model "
        "does not check it against the reliefs deducted: enter no more than "
        "was deducted in reaching the taxable profits supplied. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269DC",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269DCA",
    )
