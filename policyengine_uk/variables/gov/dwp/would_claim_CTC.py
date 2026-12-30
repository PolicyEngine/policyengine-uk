from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.legacy_benefits_closed import (
    claimant_or_partner_reports,
)


class would_claim_CTC(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Child Tax Credit"
    documentation = "Whether this family would claim Child Tax Credit if eligible"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        reported_ctc = claimant_or_partner_reports(
            benunit, period, "child_tax_credit_reported"
        )
        claims_all_entitled_benefits = benunit("claims_all_entitled_benefits", period)
        return reported_ctc | claims_all_entitled_benefits
