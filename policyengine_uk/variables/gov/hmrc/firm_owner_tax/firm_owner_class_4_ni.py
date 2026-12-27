from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_owner_tax import owner_class_4_ni


class firm_owner_class_4_ni(Variable):
    value_type = float
    entity = Firm
    label = (
        "Class 4 NICs on the owners' trading profit, if this profit were the "
        "owner's only income"
    )
    documentation = (
        "Illustrative. Each owner's Class 4 contributions on "
        "firm_owner_trading_profit, with no annual maximum, times the number "
        "of owners. The household ni_class_4 is the source of truth. Never "
        "part of firm_tax, firm_only_tax or firm incidence."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/15"

    def formula(firm, period, parameters):
        hmrc = parameters(period).gov.hmrc
        profit = firm("firm_owner_trading_profit", period)
        owners = firm("firm_owners", period)
        return owner_class_4_ni(profit, hmrc) * owners
