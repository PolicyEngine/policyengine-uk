from policyengine_uk.model_api import *


class firm_wics_levy_paid(Variable):
    value_type = float
    entity = Firm
    label = "Water Industry Commission for Scotland levy"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the firm's "
        "share of the Water Industry Commission for Scotland levy: £1.93m "
        "planned from licensed providers together in 2026-27 (and £2.37m "
        "from Scottish Water). The split between licensed providers is not "
        "published, so the firm supplies its amount. A term of "
        "firm_statutory_levies through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://wics.scot/publications/our-performance/corporate-plan/corporate-plan-2021-27/budgets"
