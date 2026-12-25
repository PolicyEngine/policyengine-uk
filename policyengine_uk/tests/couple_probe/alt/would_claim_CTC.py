from policyengine_uk.model_api import *
from policyengine_uk.utils.entered_couple_probe import is_claimant_or_entered_partner


class would_claim_CTC(Variable):
    value_type = bool
    entity = BenUnit
    label = "Would claim Child Tax Credit"
    documentation = "Whether this family would claim Child Tax Credit if eligible"
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2002/21/section/3"

    def formula(benunit, period, parameters):
        person = benunit.members
        # Another member's own award is not this family's claim.
        reported_ctc = benunit.any(
            is_claimant_or_entered_partner(person, period)
            & (person("child_tax_credit_reported", period) > 0)
        )
        claims_all_entitled_benefits = benunit("claims_all_entitled_benefits", period)
        return reported_ctc | claims_all_entitled_benefits
