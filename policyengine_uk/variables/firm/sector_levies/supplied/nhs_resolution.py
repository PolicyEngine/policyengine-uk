from policyengine_uk.model_api import *


class firm_cnst_contributions_paid(Variable):
    value_type = float
    entity = Firm
    label = "Clinical Negligence Scheme for Trusts contributions"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the yearly "
        "contribution an independent sector provider of NHS care pays as a "
        "member of the Clinical Negligence Scheme for Trusts, priced member "
        "by member by NHS Resolution from actuarial forecasts. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://resolution.nhs.uk/services/claims-management/clinical-schemes/clinical-negligence-scheme-for-trusts/"
