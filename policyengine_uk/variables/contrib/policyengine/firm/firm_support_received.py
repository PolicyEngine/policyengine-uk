from policyengine_uk.model_api import *


class firm_support_received(Variable):
    label = "Support the firm receives"
    documentation = (
        "All grants and support payments the firm receives in the year: "
        "firm_exchequer_support_received plus "
        "firm_levy_funded_support_received. Each pound sits in exactly one "
        "part. It is reported beside the firm's tax, never netted off it, and "
        "excludes reliefs and payable tax credits, which are in the tax "
        "rules, and sales to the state, which are in "
        "firm_public_service_income. It is not a term of gov_spending."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    adds = [
        "firm_exchequer_support_received",
        "firm_levy_funded_support_received",
    ]
