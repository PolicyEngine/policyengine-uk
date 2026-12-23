from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fos_relevant_accounts(Variable):
    value_type = float
    entity = Firm
    label = "Relevant accounts for the FOS general levy"
    documentation = (
        "Number of accounts relevant to the activities in DISP 2.6.1R at 31"
        " December, the tariff base of FOS industry block 1 (deposit "
        "acceptors and home finance providers). Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees5/fees5s10",)
