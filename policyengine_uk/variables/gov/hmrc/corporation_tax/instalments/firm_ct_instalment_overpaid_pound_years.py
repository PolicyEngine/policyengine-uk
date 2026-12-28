from policyengine_uk.model_api import *


class firm_ct_instalment_overpaid_pound_years(Variable):
    value_type = float
    entity = Firm
    label = "Pound-years of overpaid corporation tax instalments"
    documentation = (
        "The corporation tax the company overpaid in quarterly instalments, "
        "each pound times the share of a year it was overpaid: £400 overpaid "
        "for 3 months is 100. Amount supplied. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.gov.uk/government/publications/rates-and-allowances-hmrc-interest-rates-for-late-and-early-payments/rates-and-allowances-hmrc-interest-rates"
