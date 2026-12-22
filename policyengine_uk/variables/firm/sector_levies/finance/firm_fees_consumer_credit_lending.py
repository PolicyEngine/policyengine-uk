from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_consumer_credit_lending(Variable):
    value_type = float
    entity = Firm
    label = "Value of consumer credit lending for the debt advice levies"
    documentation = (
        "Value of lending in column A of data item CCR003 (the CC.3 tariff "
        "base of the SFGB debt advice levy and the devolved authorities "
        "debt advice levy), in pounds. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://handbook.fca.org.uk/handbook/fees7a/fees7as6",
        "https://handbook.fca.org.uk/handbook/fees7b/fees7bs3",
    )
