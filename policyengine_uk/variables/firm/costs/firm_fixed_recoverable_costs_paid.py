from policyengine_uk.model_api import *


class firm_fixed_recoverable_costs_paid(Variable):
    value_type = float
    entity = Firm
    label = "Fixed recoverable costs the firm paid to the other party"
    documentation = (
        "Fixed recoverable costs the firm paid in the year as the paying "
        "party (usually the losing party) in civil claims in England and "
        "Wales under CPR Part 45: the amounts in Practice Direction 45 "
        "Tables 1 to 15, 15A and 17 for the claims, track, complexity band and stage "
        "reached, plus the 12.5% London weighting where it applies (r "
        "45.3), net of VAT. An amount supplied, not a computed rule: one "
        "claim needs its track, band, stage and damages, so the tables "
        "are not coded. A term of firm_penalties_and_awards through the "
        "fee table, with the other party as payee. Legal costs are not a "
        "penalty: whether they are deductible for corporation tax is to "
        "be settled on its own, not taken from the penalties in that "
        "total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2023/572/schedule/3/made",
        "https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part45-fixed-costs/practice-direction-45-fixed-costs",
    )
