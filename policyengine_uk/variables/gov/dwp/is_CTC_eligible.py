from policyengine_uk.model_api import *
from policyengine_uk.utils.tax_credit_claims import earlier_claim_ended_report


class is_CTC_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Child Tax Credit eligibility"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/8",
        "https://www.legislation.gov.uk/ukpga/2002/21/section/3",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/8",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/6",
    )

    def formula(benunit, period, parameters):
        reported = add(benunit, period, ["child_tax_credit_reported"]) > 0
        new_claim = benunit("can_claim_tax_credits_before_uc", period) & benunit(
            "would_claim_CTC", period
        )
        already_claiming = (reported | new_claim) & ~(
            benunit("claims_universal_credit", period)
            | benunit("legacy_benefits_closed", period)
        )
        if 2023 <= period.start.year <= 2024:
            already_claiming &= ~earlier_claim_ended_report(
                benunit, period, parameters, "child_tax_credit_reported"
            )
        return (
            benunit.any(
                benunit.members(
                    "is_child_or_qualifying_young_person_for_child_tax_credit", period
                )
            )
            & already_claiming
        )
