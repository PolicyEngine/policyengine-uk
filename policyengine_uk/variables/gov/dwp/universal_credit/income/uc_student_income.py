from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import round_half_up


class uc_student_income(Variable):
    value_type = float
    entity = Person
    label = "Student income for Universal Credit"
    documentation = (
        "Universal Credit counts the available maintenance loan before the "
        "student finance means test, the qualifying parts of any grant and "
        "maintenance paid for a partner included in the award. The model "
        "apportions the amount over the applicable assessment periods of the "
        "course, applies the disregard and rounding to each period and sums "
        "the income over the assessment periods in the award."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "student_on_current_course"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/6/2026-11-25",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68/2026-11-25",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/69/2026-11-25",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/70/2026-11-25",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/71/2026-11-25",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/7/2026-11-25",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/71/2026-11-25",
        "https://www.gov.uk/guidance/universal-credit-and-students",
        "https://assets.publishing.service.gov.uk/media/6a21731056e988a798b38647/adm-h6.pdf",
    )

    def formula(person, period, parameters):
        loan = person("available_student_maintenance_loan", period)

        benunit = person.benunit
        claimants = benunit.members("is_uc_single_or_joint_claimant", period)
        partner_in_award = benunit.sum(claimants) > claimants
        grant_for_partner = partner_in_award & ~person(
            "adult_dependants_grant_has_other_adult_dependant", period
        )
        # Regulations 68(3)(b) and 70(e) count maintenance for a person in the award.
        dependants_grant = person("adult_dependants_grant", period) * grant_for_partner
        has_housing_element = benunit("uc_housing_costs_element", period) > 0
        rent_grant = person("student_grant_for_rent", period)
        second_home_grant = person("uc_student_grant_for_second_home", period)
        grant = (
            dependants_grant
            + where(loan == 0, person("student_maintenance_grant", period), 0)
            + where((loan == 0) | has_housing_element, rent_grant, 0)
            + where(has_housing_element, second_home_grant, 0)
        )

        course_periods = np.clip(
            person("uc_student_income_assessment_periods", period), 0, MONTHS_IN_YEAR
        )
        _, award_periods = uc_student_income_award_window(person, period)
        disregard = parameters(
            period
        ).gov.dwp.universal_credit.means_test.student_income_disregard
        course_income = round_half_up(loan + grant)
        monthly_income = max_(0, course_income / max_(1, course_periods) - disregard)
        # Regulation 6 rounds the amount for each assessment period to the nearest penny.
        return round_half_up(monthly_income) * award_periods


def uc_student_income_award_window(person, period):
    """First assessment period and count of student-income periods in the award."""
    first = max_(1, person("uc_student_income_first_award_period", period))
    course_periods = person("uc_student_income_assessment_periods", period)
    student_periods = person("uc_student_income_assessment_periods_in_award", period)
    total_award_periods = np.clip(
        person.benunit("uc_assessment_periods_in_award", period), 0, MONTHS_IN_YEAR
    )
    count = max_(
        0, min_(min_(student_periods, course_periods), total_award_periods - first + 1)
    )
    return first, count
