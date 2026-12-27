from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_modified_eligible_liabilities(Variable):
    value_type = float
    entity = Firm
    label = "Modified eligible liabilities for regulatory fees"
    documentation = (
        "The firm's modified eligible liabilities (MELs), the tariff base "
        "of FCA fee block A.1 and PRA fee block A1 (deposit acceptors), in "
        "pounds. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://handbook.fca.org.uk/handbook/fees4/fees4s20",
        "https://www.prarulebook.co.uk/pra-rules/fees",
    )
