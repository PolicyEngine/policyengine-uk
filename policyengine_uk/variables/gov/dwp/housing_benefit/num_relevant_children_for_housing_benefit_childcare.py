from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    housing_benefit_award,
)


def childcare_age_conditions(benunit, period, parameters):
    """Return children already eligible and those added by an award."""
    person = benunit.members
    p = parameters(period).gov.dwp.housing_benefit.means_test.childcare
    child = person("is_child_or_young_person_for_housing_benefit", period)
    disabled = person("is_disabled_for_benefits", period) | person("is_blind", period)
    limit = p.child_age_limit
    age = person("age", period)
    eligible = child & (age < where(disabled, limit.disabled, limit.standard))
    extended = child & ~eligible & (age < limit.disabled)
    for benefit in p.disabled_child_benefits:
        disabled = disabled | housing_benefit_award(person, period, parameters, benefit)
    return eligible, extended & disabled


class num_relevant_children_for_housing_benefit_childcare(Variable):
    """Children whose ages permit relevant Housing Benefit childcare charges.

    Regulation 28(6) ends eligibility on the day before the first Monday
    in September after the fifteenth birthday (sixteenth if disabled).
    Annual integer ages approximate this with exclusive limits of 16 and
    17. The legacy-benefit family definition excludes claimants/partners.
    The deduction separately checks which children have paid care when
    an award extends the age limit.
    A child is disabled with an award that regulation 28(13) lists, with
    blindness or with the generic disability input;
    historic certification and suspended-payment cases are unobserved.
    """

    value_type = int
    entity = BenUnit
    label = "Relevant children for Housing Benefit childcare charges"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/27",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/31",
    )

    def formula(benunit, period, parameters):
        eligible, extended = childcare_age_conditions(benunit, period, parameters)
        return benunit.sum(eligible | extended)
