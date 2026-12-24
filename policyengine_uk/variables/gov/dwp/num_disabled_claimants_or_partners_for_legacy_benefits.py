from policyengine_uk.model_api import *


def meets_legacy_disability_premium_condition(person, period, parameters):
    """Identify the member whose disability qualifies the family for the premium.

    A qualifying award counts whether or not the generic disability input is
    set."""
    premia = parameters(period).gov.dwp.disability_premia
    qualifying_award = add(person, period, premia.disability_qualifying_benefits) > 0
    return person("is_disabled_for_benefits", period) | qualifying_award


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
