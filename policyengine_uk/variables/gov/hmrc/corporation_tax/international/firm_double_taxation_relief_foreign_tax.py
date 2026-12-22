from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_double_taxation_relief_foreign_tax(Variable):
    value_type = float
    entity = Firm
    label = "Firm foreign tax creditable against corporation tax"
    documentation = (
        "Foreign tax payable under the law of the territory concerned on the "
        "income and gains in firm_double_taxation_relief_income, for which "
        "credit is allowed against corporation tax (Taxation (International "
        "and Other Provisions) Act 2010 s.18(3)), including underlying tax "
        "on a dividend where the arrangements allow it. It is the foreign "
        "tax before the s.42 limit, which the model applies: leave out tax "
        "above the rate a treaty allows, tax the company could have avoided "
        "by taking reasonable steps (s.33) and tax that is repayable. Leave "
        "out tax on the profits of a foreign permanent establishment "
        "covered by the branch exemption election (s.18(3A)), and foreign "
        "tax on CFC profits, which is creditable tax in firm_cfc_charge "
        "instead. An amount not already deducted in "
        "firm_taxable_trading_profit or firm_non_trading_profits: s.31(2)(a) "
        "bars a deduction for foreign tax where credit is allowed. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/18",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/31",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/33",
    )
