from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_claimant_has_limited_capability_for_work import (
    hb_excludes_disability_premium,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _working_age_hospital_scope,
)

FIRST_PREMIUM_RATE_YEAR = 2015


class housing_benefit_hospital_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit disability premium for a hospital patient"
    documentation = (
        "The disability premium in a working-age Housing Benefit applicable "
        "amount where the claimant or partner counts as disabled only because "
        "a disability benefit stopped while they are in hospital. It is zero "
        "where disability_premium already pays, so the premium counts once. "
        "The patient must be under the qualifying age for State Pension "
        "Credit, and the claimant must not have limited capability for work "
        "(housing_benefit_claimant_has_limited_capability_for_work). "
        "They must have received the benefit before the stay stopped it, so an "
        "award that began during the stay and was never paid does not count "
        "(disability_benefit_first_awarded_during_hospital_stay). "
        "The hospital inputs cover Attendance Allowance, the daily living "
        "component of Personal Independence Payment and Adult Disability "
        "Payment, Pension Age Disability Payment, and the care component of "
        "Disability Living Allowance at the middle or highest rate. The law "
        "also covers a mobility component or lowest rate care component that "
        "stopped, which those inputs do not record."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/13",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        aa_or_dla = person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
        modern = person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        if (
            period.start.year < FIRST_PREMIUM_RATE_YEAR
            or not (aa_or_dla | modern).any()
        ):
            return benunit.empty_array()

        # Para. 13(1)(a)(iii) has applied since the 2006 Regulations began and
        # (iiia) since Personal Independence Payment did: the dates that
        # para. 14(5) has for the severe disability premium.
        coverage = parameters(
            period
        ).gov.dwp.housing_benefit.hospital_severe_disability_premium
        country = benunit.household("country", period)
        modern_covered = where(
            country == country.possible_values.NORTHERN_IRELAND,
            coverage.northern_ireland.modern_disability,
            coverage.great_britain.modern_disability,
        )
        # Each head asks for someone who "was in receipt of" the benefit.
        stopped = (aa_or_dla | (modern & benunit.project(modern_covered))) & ~person(
            "disability_benefit_first_awarded_during_hospital_stay", period
        )
        # Para. 12: the person who meets para. 13(1)(a) must be under the
        # qualifying age.
        patient = (
            stopped
            & person("is_claimant_or_partner", period)
            & ~person("has_attained_state_pension_credit_qualifying_age", period)
        )
        applies = (
            benunit.any(patient)
            & _working_age_hospital_scope(benunit, period, parameters)
            & (
                (benunit("disability_premium", period) == 0)
                | hb_excludes_disability_premium(benunit, period)
            )
            # Para. 13(9).
            & ~benunit(
                "housing_benefit_claimant_has_limited_capability_for_work", period
            )
        )
        p = parameters(period).gov.dwp.disability_premia
        weekly_amount = (
            benunit("is_single", period) * p.disability_single
            + benunit("is_couple", period) * p.disability_couple
        )
        return applies * weekly_amount * WEEKS_IN_YEAR
