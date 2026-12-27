from policyengine_uk.model_api import *


class firm_eii_indirect_compensation_eligible(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is eligible for EII indirect cost compensation"
    documentation = (
        "Whether the firm is eligible for compensation for the indirect costs "
        "of the UK ETS and the Carbon Price Support mechanism: its sector is "
        "in Table 1 of the guidance (4-digit SIC) and it passes the 5% test "
        "(indirect costs at least 5% of GVA on average over the reference "
        "years, and in at least 3 of 5 years). Read by "
        "firm_eii_indirect_cost_compensation_receipt. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/uk-emissions-trading-scheme-and-carbon-price-support-apply-for-compensation/compensation-for-the-indirect-costs-of-the-uk-ets-and-the-cps-mechanism-guidance-for-applicants"
