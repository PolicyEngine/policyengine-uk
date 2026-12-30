from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.legacy_benefits_closed import (
    claimant_or_partner_reports,
)


class is_CTC_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Child Tax Credit eligibility"
    definition_period = YEAR
    reference = "Tax Credits Act 2002 s. 8"

    def formula(benunit, period, parameters):
        reported = claimant_or_partner_reports(
            benunit, period, "child_tax_credit_reported"
        )
        new_claim = benunit("can_claim_tax_credits_before_uc", period) & benunit(
            "would_claim_CTC", period
        )
        already_claiming = (reported | new_claim) & ~(
            benunit("claims_universal_credit", period)
            | benunit("legacy_benefits_closed", period)
        )
        return (
            benunit.any(
                benunit.members(
                    "is_child_or_qualifying_young_person_for_child_tax_credit", period
                )
            )
            & already_claiming
        )
