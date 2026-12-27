from policyengine_uk.model_api import *


class firm_eii_benchmarked_electricity_mwh(Variable):
    value_type = float
    entity = Firm
    label = "Benchmarked electricity for EII indirect cost compensation"
    documentation = (
        "For eligible products with a product-specific electricity "
        "consumption efficiency benchmark, the benchmark times baseline "
        "output (E x BO), in MWh, summed over products. Read by "
        "firm_eii_indirect_cost_compensation_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "MWh"
    reference = "https://www.gov.uk/government/publications/uk-emissions-trading-scheme-and-carbon-price-support-apply-for-compensation/compensation-for-the-indirect-costs-of-the-uk-ets-and-the-cps-mechanism-guidance-for-applicants"
