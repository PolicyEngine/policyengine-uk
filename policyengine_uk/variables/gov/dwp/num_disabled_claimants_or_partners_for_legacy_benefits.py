from policyengine_uk.model_api import *


def has_award_for_legacy_disability_premium(person, period, parameters):
    """A person who is blind or receives a benefit that qualifies for the
    disability premium, at any age."""
    premia = parameters(period).gov.dwp.disability_premia
    qualifying_award = person("is_blind", period)
    for benefit in premia.disability_qualifying_benefits:
        qualifying_award = qualifying_award | (person(benefit, period) > 0)
    return qualifying_award


def meets_legacy_disability_premium_condition(person, period, parameters):
    """Identify the member whose disability qualifies the family for the premium.

    A person under the qualifying age for State Pension Credit qualifies with
    a listed benefit or blindness, whether or not the generic disability input
    is set. The generic input and the two Scottish payments still count at any
    age, in every scheme. Housing Benefit has an age limit for them too, but
    Scotland's Council Tax Reduction, which shares this test, dropped its age
    limit for the enhanced premium in June 2022 (S.S.I. 2022/161), so a limit
    here needs a separate test for each scheme."""
    under_age = ~person("has_attained_state_pension_credit_qualifying_age", period)
    return (
        person("is_disabled_for_benefits", period)
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
        | (
            has_award_for_legacy_disability_premium(person, period, parameters)
            & under_age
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
        "The count is restricted to claimants and partners. The model does "
        "not test whether a claimant is treated as having limited capability "
        "for work, which rules the premium out."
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
