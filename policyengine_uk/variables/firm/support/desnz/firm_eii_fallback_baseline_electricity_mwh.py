from policyengine_uk.model_api import *


class firm_eii_fallback_baseline_electricity_mwh(Variable):
    value_type = float
    entity = Firm
    label = "Baseline electricity for EII products without a benchmark"
    documentation = (
        "For eligible products with no product-specific benchmark, the "
        "baseline electricity consumption (BEC), in MWh, summed over "
        "products; the rule applies the fall-back benchmark to it. Read by "
        "firm_eii_indirect_cost_compensation_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "MWh"
    reference = "https://www.gov.uk/government/publications/uk-emissions-trading-scheme-and-carbon-price-support-apply-for-compensation/compensation-for-the-indirect-costs-of-the-uk-ets-and-the-cps-mechanism-guidance-for-applicants"
