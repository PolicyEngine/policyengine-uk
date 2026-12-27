from policyengine_uk.model_api import *


class firm_eii_ets_liable_electricity_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of electricity liable for UK ETS costs, prior year"
    documentation = (
        "G for the UK ETS part of EII indirect cost compensation: the share "
        "of the firm's electricity consumption liable for UK ETS costs in "
        "the year before, from 0 to 1. Read by "
        "firm_eii_indirect_cost_compensation_receipt. Defaults to 0, which "
        "gives no UK ETS compensation."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    reference = "https://www.gov.uk/government/publications/uk-emissions-trading-scheme-and-carbon-price-support-apply-for-compensation/compensation-for-the-indirect-costs-of-the-uk-ets-and-the-cps-mechanism-guidance-for-applicants"
