from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_owner_tax import owner_class_2_ni


class firm_owner_class_2_ni(Variable):
    value_type = float
    entity = Firm
    label = (
        "Class 2 NICs on the owners' trading profit, if this profit were the "
        "owner's only income"
    )
    documentation = (
        "Illustrative. Each owner's Class 2 contributions for a full year of "
        "self-employment on firm_owner_trading_profit, times the number of "
        "owners. 0 from 2024-25, when the flat rate is nil. The household "
        "ni_class_2 is the source of truth. Never part of firm_tax, "
        "firm_only_tax or firm incidence."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/11"

    def formula(firm, period, parameters):
        hmrc = parameters(period).gov.hmrc
        profit = firm("firm_owner_trading_profit", period)
        owners = firm("firm_owners", period)
        return owner_class_2_ni(profit, hmrc, period.start.year) * owners
