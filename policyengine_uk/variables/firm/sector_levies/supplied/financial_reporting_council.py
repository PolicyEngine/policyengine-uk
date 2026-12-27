from policyengine_uk.model_api import *


class firm_frc_audit_regulation_costs_paid(Variable):
    value_type = float
    entity = Firm
    label = "FRC audit regulation costs passed on by a recognised supervisory body"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the share of "
        "the FRC's audit regulation costs (audit quality review, audit "
        "market and audit firm supervision, case costs; £26.1m for 2026-27) "
        "that the firm's recognised supervisory body (ICAEW, ICAS, ACCA or "
        "CAI) passes on to it as an audit firm under its own scale. No "
        "national per-firm rate is published. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.frc.org.uk/docs/9173/html/"
