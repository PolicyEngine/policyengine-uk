from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fca_average_outstanding_electronic_money(Variable):
    value_type = float
    entity = Firm
    label = "FCA fee block G.10 average outstanding electronic money"
    documentation = (
        "Average outstanding electronic money for FCA fee block G.10, as "
        "defined in regulation 2(1) of the Electronic Money Regulations: "
        "the average total financial liabilities related to electronic money "
        "in issue at the end of each calendar day over the twelve months to "
        "31 December before the fee year (FEES 4 Annex 11R Parts 3 and 4). "
        "Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s15",)
