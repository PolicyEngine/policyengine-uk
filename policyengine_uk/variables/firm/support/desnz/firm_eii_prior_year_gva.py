from policyengine_uk.model_api import *


class firm_eii_prior_year_gva(Variable):
    value_type = float
    entity = Firm
    label = "Firm gross value added in the prior year, for EII compensation"
    documentation = (
        "The firm's gross value added (EBITDA plus staff costs) in the "
        "year before, as used by EII indirect cost compensation to set the "
        "costs it bears (1.5% of it). Read by "
        "firm_eii_indirect_cost_compensation_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/uk-emissions-trading-scheme-and-carbon-price-support-apply-for-compensation/compensation-for-the-indirect-costs-of-the-uk-ets-and-the-cps-mechanism-guidance-for-applicants"
