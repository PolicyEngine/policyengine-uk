from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cfc_apportioned_creditable_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm share of controlled foreign companies' creditable tax"
    documentation = (
        "Q% of each controlled foreign company's creditable tax apportioned "
        "to the company at step 3 of Taxation (International and Other "
        "Provisions) Act 2010 s.371BC(1), summed as for "
        "firm_cfc_apportioned_chargeable_profits. Creditable tax is the "
        "double taxation relief the CFC would get for foreign tax on the "
        "income in its chargeable profits, income tax set off, UK tax "
        "actually charged on that income, and any foreign CFC charge paid "
        "on it, less amounts repayable (s.371PA). Amount supplied. Where "
        "the company has several CFCs, supply for each CFC no more than its "
        "own charge before creditable tax, as one CFC's creditable tax "
        "cannot reduce the charge on another. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371BC",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/371PA",
    )
