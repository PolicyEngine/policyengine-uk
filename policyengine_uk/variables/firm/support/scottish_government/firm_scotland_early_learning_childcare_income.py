from policyengine_uk.model_api import *


class firm_scotland_early_learning_childcare_income(Variable):
    value_type = float
    entity = Firm
    label = "Funded early learning and childcare income (Scotland)"
    documentation = (
        "An amount supplied, not a computed rule: Payments the firm "
        "received in the year from Scottish councils for funded early "
        "learning and childcare hours. Each council sets its own rate, so "
        "the firm supplies the amount. Revenue for a service sold to the "
        "state, not support: a term of the firm_public_service_income memo, "
        "which is in no total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.parliament.scot/chamber-and-committees/research-prepared-for-parliament/research-briefings/2026/7/28/sb-2647/current-provision-and-policy-development"
