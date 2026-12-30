from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_awards import positive_award


def housing_benefit_award(person, period, parameters, benefit):
    paid = positive_award(person, period, benefit)
    if (
        benefit == "pip"
        and not parameters(period).gov.dwp.disability_premia.ni_pip_qualifies
    ):
        country = person.household("country", period)
        paid = paid & (country != country.possible_values.NORTHERN_IRELAND)
    if benefit == "incapacity_benefit":
        # Only the long-term benefit counts (Sch 3 para 13(1)(a)(i)). The amount
        # doesn't show which one is paid, so the person has to be entered as
        # long term. Para 13(7) also counts the short-term benefit of someone who
        # is terminally ill. The model has no input for that.
        paid = paid & (person("incapacity_benefit_long_term", period) == 1)
    return paid


def has_award_for_legacy_disability_premium(person, period, parameters):
    """A person who is blind or receives a benefit that qualifies for the
    disability premium, at any age."""
    premia = parameters(period).gov.dwp.disability_premia
    qualifying_award = person("is_blind", period)
    for benefit in premia.disability_qualifying_benefits:
        qualifying_award = qualifying_award | housing_benefit_award(
            person, period, parameters, benefit
        )
    return qualifying_award


def has_limited_capability_for_work(person, period):
    """An employment and support allowance award of the person's own, credits
    for limited capability for work, or Universal Credit's assessment of it.
    That assessment defaults to the generic disability input, which gives the
    premium by itself. The credits are also given for incapacity for work, which
    doesn't bar the premium: a recipient of Incapacity Benefit or Severe
    Disablement Allowance has them for that."""
    incapacity = (person("incapacity_benefit", period) > 0) | (
        person("sda_pre_overlap", period) > 0
    )
    return (
        person("has_own_esa_award", period)
        | (person("receives_limited_capability_for_work_credits", period) & ~incapacity)
        | person("uc_limited_capability_for_work", period)
        | person("uc_limited_capability_for_WRA", period)
    )


def limited_capability_rules_out_disability_premium(
    person, period, applicant, assessment, bars_alone=False
):
    """Whether limited capability for work rules the premium out for a
    member's family.

    A claimant who has, or is treated as having, limited capability for work is
    not entitled to it (SI 2006/213 Sch 3 para 13(9)). The bar is on the
    claimant, and a partner's award can give the premium (para 12(b)(ii)), so a
    couple can claim through a member without limited capability: only where
    neither is without it is the premium ruled out. ``applicant`` marks the
    people who make the claim, and ``bars_alone`` those whose limited capability
    is enough by itself."""
    limited_capability = has_limited_capability_for_work(person, period)
    barred = person.benunit(assessment, period)
    # An assessment supplied for another family defaults to False here.
    # Keep independent evidence that every possible claimant is barred.
    return (
        barred
        | ~person.benunit.any(applicant & ~limited_capability)
        | person.benunit.any(bars_alone & limited_capability)
    )


def meets_legacy_disability_premium_condition(
    person, period, parameters, applicant=None, bars_alone=False
):
    """Identify the member whose disability qualifies the family for the premium.

    A person under the qualifying age for State Pension Credit qualifies with
    a listed benefit or blindness, whether or not the generic disability input
    is set, unless limited capability for work rules the premium out. The generic
    input and the two Scottish payments still count at any age and whatever the
    capability for work, in every scheme. The ordinary premium still tests
    the award holder's age even in Scottish mixed-age couples, where SSI
    2022/161 reg 3(4)(g) instead tests either partner's age.

    ``applicant`` marks who makes the claim: unless given, the named Housing
    Benefit claimant, or else the claimant and partner. See
    limited_capability_rules_out_disability_premium."""
    without_award = (
        person("is_disabled_for_benefits", period)
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
    )
    if period.start.year < 2015:
        # The model has no rates of the disability awards before 2015.
        return without_award
    if applicant is None:
        applicant = person("is_claimant_or_partner", period)
        named = applicant & person("is_housing_benefit_claimant", period)
        applicant = where(person.benunit.any(named), named, applicant)
        assessment = "housing_benefit_claimant_has_limited_capability_for_work"
    else:
        assessment = "council_tax_reduction_applicant_has_limited_capability_for_work"
    under_age = ~person("has_attained_state_pension_credit_qualifying_age", period)
    return without_award | (
        has_award_for_legacy_disability_premium(person, period, parameters)
        & under_age
        & ~limited_capability_rules_out_disability_premium(
            person, period, applicant, assessment, bars_alone
        )
    )


class num_disabled_claimants_or_partners_for_legacy_benefits(Variable):
    value_type = int
    entity = BenUnit
    label = "Disabled claimants or partners for legacy benefits"
    documentation = (
        "Claimants and partners satisfying the model's disability indicator "
        "or receiving a benefit that qualifies for the disability premium "
        "(gov.dwp.disability_premia.disability_qualifying_benefits). "
        "The count is restricted to claimants and partners. Limited capability "
        "for work, shown by an employment and support allowance award, "
        "credits or Universal Credit's assessment, rules the premium out for "
        "those benefits, but not for the disability indicator or the two "
        "Scottish payments. Before 2015, for which the model has no rates of "
        "the benefits, only the indicator and those two payments count."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2022/177/contents",
        "https://www.gov.uk/disability-premiums/eligibility",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        return benunit.sum(
            person("is_claimant_or_partner", period)
            & meets_legacy_disability_premium_condition(person, period, parameters)
        )
