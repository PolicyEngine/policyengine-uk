from policyengine_uk.model_api import *
from policyengine_uk.utils.entered_couple_probe import is_claimant_or_entered_partner


class is_CTC_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Child Tax Credit eligibility"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/8",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        # Only the claimant's or partner's own award shows a claim by this
        # family (TCA 2002 s.3(1) and (3)).
        already_claiming = benunit.any(
            is_claimant_or_entered_partner(person, period)
            & (person("child_tax_credit_reported", period) > 0)
        ) & ~(
            benunit("claims_universal_credit", period)
            | benunit("legacy_benefits_closed", period)
        )
        return (
            benunit.any(
                person(
                    "is_child_or_qualifying_young_person_for_child_tax_credit", period
                )
            )
            & already_claiming
        )
