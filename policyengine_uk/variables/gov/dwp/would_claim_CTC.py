from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income.claims_all_entitled_benefits import (
    claims_unreported_tax_credits,
)


class would_claim_CTC(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Child Tax Credit"
    documentation = "Whether this family would claim Child Tax Credit if eligible"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        reported_ctc = add(benunit, period, ["child_tax_credit_reported"]) > 0
        return reported_ctc | claims_unreported_tax_credits(benunit, period)
