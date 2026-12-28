from policyengine_uk.model_api import *


class firm_packaging_recycling_evidence_cost(Variable):
    value_type = float
    entity = Firm
    label = "Cost of packaging recycling evidence (PRNs and PERNs)"
    documentation = (
        "Memo only, and an amount supplied by the firm, not a computed rule: "
        "what a large packaging producer paid in the year for packaging "
        "recycling notes (PRNs) and packaging export recycling notes (PERNs), "
        "the only evidence the law accepts that it met its recycling "
        "obligations (SI 2024/1332 reg 40). The price is a market price, paid "
        "to the reprocessor or exporter that issued the note, not a fee or "
        "tax set by law. So it is in no total: not firm_statutory_cost, not "
        "the fee table totals and not any tax total. It is separate from "
        "firm_packaging_epr_fee. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2024/1332/regulation/40"
