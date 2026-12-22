from policyengine_uk.model_api import *


class firm_opred_decommissioning_expenses_paid(Variable):
    value_type = float
    entity = Firm
    label = "Offshore decommissioning commissioned-work expenses"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the expenses "
        "of work the Secretary of State commissions on the firm's "
        "abandonment programmes, charged at cost on top of the hourly "
        "officer charges (SI 2026/853 reg 6, term G). A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2026/853/made"
