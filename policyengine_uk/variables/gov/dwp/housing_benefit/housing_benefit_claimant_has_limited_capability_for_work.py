from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import explicitly_false_rows
from policyengine_uk.utils.supplied_inputs import supplied_input


def claimant_assessed(benunit, period, assessed):
    """Reg 82(1): either partner may claim unless one is named."""
    person = benunit.members
    member = person("is_claimant_or_partner", period)
    named = member & person("is_housing_benefit_claimant", period)
    return where(
        benunit.any(named),
        benunit.any(named & assessed),
        benunit.any(member) & ~benunit.any(member & ~assessed),
    )


def entered_uc_decision(person, period):
    # Calculated UC flags can reflect disability benefit receipt alone.
    work = supplied_input(person, "uc_limited_capability_for_work", period)
    activity = supplied_input(person, "uc_limited_capability_for_WRA", period)
    if work is None and activity is None:
        return person.filled_array(False)
    return (False if work is None else work) | (False if activity is None else activity)


def has_hb_child(benunit, period):
    return benunit.any(
        benunit.members("is_child_or_young_person_for_housing_benefit", period)
    )


def hb_claimant_limited_capability(benunit, period):
    """Apply the UC evidence only to HB. The shared premium and Council Tax
    Reduction also read the family variable directly."""
    name = "housing_benefit_claimant_has_limited_capability_for_work"
    answer = benunit(name, period)
    person = benunit.members
    uc = entered_uc_decision(person, period)
    if not uc.any():
        return answer
    assessed = person("has_own_esa_award", period) | uc
    return answer | (
        benunit.any(uc & person("is_claimant_or_partner", period))
        # Keep the existing family answer until child allowances are included (#2825).
        & ~has_hb_child(benunit, period)
        & ~explicitly_false_rows(benunit, name, period)
        & claimant_assessed(benunit, period, assessed)
    )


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
        "when both have evidence or the claimant's entitlement is known, "
        "and the couple gets the higher of the two premiums that either "
        "partner's claim would bring. "
        "For Housing Benefit alone, an entered Universal Credit assessment "
        "(uc_limited_capability_for_work or uc_limited_capability_for_WRA) "
        "also counts for that person unless the family enters false here. "
        "For families with children or young people, the model keeps the "
        "ordinary premium calculation while child allowances are missing. "
        "Neither a UC assessment nor this answer establishes ESA group membership. "
        "This input does not give the claimant the 20 pounds a week earnings "
        "disregard for the work-related activity group "
        "(housing_benefit_special_earnings_disregard_eligible). "
        "A claimant with limited capability for "
        "work who has only National Insurance credits needs this input unless "
        "a Universal Credit decision is entered, because "
        "the same credits also cover weeks of statutory sick pay."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/13",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/82",
    )

    def formula(benunit, period, parameters):
        own = benunit.members("has_own_esa_award", period)
        main_phase = benunit("housing_benefit_has_main_phase_esa", period)
        return main_phase | claimant_assessed(benunit, period, own)
