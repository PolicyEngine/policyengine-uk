from policyengine_uk.model_api import *


class housing_benefit_claimant_has_limited_capability_for_work(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit claimant has limited capability for work"
    documentation = (
        "Whether the Housing Benefit claimant has, or is treated as having, "
        "limited capability for work, as Employment and Support Allowance "
        "decides it. Such a claimant gets no disability premium. A partner's "
        "limited capability for work does not count. Housing Benefit applies "
        "this exclusion to the ordinary and hospital disability premium, for "
        "awards in payment and awards stopped in hospital. "
        "Enter it where it is known. Otherwise the model takes it from an award "
        "of Employment and Support Allowance: main-phase entitlement entered "
        "for the claimant (housing_benefit_has_main_phase_esa), or an award of "
        "their own (has_own_esa_award). Name the claimant with "
        "is_housing_benefit_claimant. Otherwise either member may claim "
        "(regulation 82(1)), so the ordinary premium is ruled out only "
        "when both have awards or the claimant's entitlement is known. "
        "This input does not give the claimant the 20 pounds a week earnings "
        "disregard for the work-related activity group "
        "(housing_benefit_special_earnings_disregard_eligible). "
        "A claimant with limited capability for "
        "work who has only National Insurance credits needs this input, because "
        "the same credits also cover weeks of statutory sick pay."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/82",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        has_award = claimant_or_partner & person("has_own_esa_award", period)
        named = claimant_or_partner & person("is_housing_benefit_claimant", period)
        everyone_has_award = benunit.any(has_award) & (
            benunit.sum(has_award) == benunit.sum(claimant_or_partner)
        )
        return benunit("housing_benefit_has_main_phase_esa", period) | where(
            benunit.any(named), benunit.any(named & has_award), everyone_has_award
        )
