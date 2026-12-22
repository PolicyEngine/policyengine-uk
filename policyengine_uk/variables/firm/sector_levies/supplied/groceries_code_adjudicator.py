from policyengine_uk.model_api import *


class firm_gca_levy_discretionary_paid(Variable):
    value_type = float
    entity = Firm
    label = "Groceries Code Adjudicator levy, discretionary part"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the part of "
        "the Groceries Code Adjudicator levy the firm was invoiced beyond "
        "its equal share: the 25% of the levy the Adjudicator splits among "
        "designated retailers by judgement (2026-27: £875,000 of the £3.5m "
        "total). A term of firm_statutory_levies through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/gca-levy-funding-policy/gca-levy-funding-policy"
