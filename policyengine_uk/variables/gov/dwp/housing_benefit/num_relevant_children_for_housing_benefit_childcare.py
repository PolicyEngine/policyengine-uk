from datetime import date

from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    housing_benefit_award,
)


def disability_award(person, period, parameters):
    """Payments common to regulation 28(11)(d) and (13)."""
    if period.start.year < 2015:
        # Disability award rates start in 2015.
        return np.zeros(person.count, dtype=bool)
    stopped = person("disability_benefit_stopped_by_hospital_stay", period)
    benefits = stopped.possible_values
    patient = person(
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
        period,
    ) & (
        (stopped == benefits.PERSONAL_INDEPENDENCE_PAYMENT)
        | (stopped == benefits.ADULT_DISABILITY_PAYMENT)
    )
    return (
        housing_benefit_award(person, period, parameters, "dla")
        | housing_benefit_award(person, period, parameters, "pip")
        | (person("child_disability_payment", period) > 0)
        | (person("adult_disability_payment", period) > 0)
        | (person("armed_forces_independence_payment", period) > 0)
        | (
            (
                patient
                | person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
            )
            & ~person("disability_benefit_first_awarded_during_hospital_stay", period)
        )
    )


def september_monday(year):
    return 1 + (-date(year, 9, 1).weekday()) % 7


def childcare_periods(person, period, parameters):
    """Family members eligible before and after this year's September Monday."""
    p = parameters(period).gov.dwp.housing_benefit.means_test.childcare.child_age_limit
    disabled = (
        person("is_disabled_for_benefits", period)
        | person("is_blind", period)
        | disability_award(person, period, parameters)
    )
    # Parameters are exclusive ages. The birthday triggering the cutoff
    # is one year earlier. A Monday birthday's following Monday is next year.
    age = where(disabled, p.disabled, p.standard) - 1
    birthday = birth_day(person, period) + age * 10000
    year = period.start.year
    child = person("is_child_or_young_person_for_housing_benefit", period)
    before = child & (birthday >= (year - 1) * 10000 + 900 + september_monday(year - 1))
    after = child & (birthday >= year * 10000 + 900 + september_monday(year))
    return before, after


class num_relevant_children_for_housing_benefit_childcare(Variable):
    """Children whose ages permit relevant Housing Benefit childcare charges.

    Regulation 28(6) ends eligibility on the day before the first Monday
    in September after the fifteenth birthday (sixteenth if disabled).
    Count children eligible for any weeks. The deduction separately checks
    whose care is paid for. Use date_of_birth or the model's 6 October age
    and months since birthday. Retain the benefits-disability and blindness
    indicators alongside awards. Do not infer past certification.
    """

    value_type = int
    entity = BenUnit
    label = "Relevant children for Housing Benefit childcare charges"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/27",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/28",
    )

    def formula(benunit, period, parameters):
        before, _ = childcare_periods(benunit.members, period, parameters)
        return benunit.sum(before)
