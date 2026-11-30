from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import round_half_up
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan import (
    maintenance_loan_excluding_special_support,
)


class uc_student_income(Variable):
    value_type = float
    entity = Person
    label = "Student income for Universal Credit"
    documentation = (
        "Universal Credit counts the available maintenance loan before means "
        "testing, excluding special support. A supplied maintenance_loan "
        "overrides the model's estimate of the maximum available. It also counts "
        "Adult Dependants' Grant for a partner included in the award. "
        "Childcare Grant, Travel Grant and Parents' Learning Allowance qualify "
        "for purpose-specific disregards. The model spreads one course year's "
        "finance over the relevant monthly assessment periods and adds the "
        "amount above the monthly disregard for each period in the award."
    )
    definition_period = YEAR
    unit = GBP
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
        loan = supplied_input(person, "maintenance_loan", period)
        if loan is None:
            loan = person("maintenance_loan_maximum", period)
        loan = maintenance_loan_excluding_special_support(
            person, period, parameters, max_(0, loan)
        )

        benunit = person.benunit
        claimants = benunit.members("is_uc_single_or_joint_claimant", period)
        partner_in_award = benunit.sum(claimants) > claimants
        grant_for_partner = partner_in_award & ~person(
            "adult_dependants_grant_has_other_adult_dependant", period
        )
        # Regulations 68(3)(b) and 70(e) count maintenance for a person in the award.
        grant = person("adult_dependants_grant", period) * grant_for_partner

        course_periods = np.clip(
            person("uc_student_income_assessment_periods", period), 0, MONTHS_IN_YEAR
        )
        award_periods = np.clip(
            person("uc_student_income_assessment_periods_in_award", period),
            0,
            course_periods,
        )
        disregard = parameters(
            period
        ).gov.dwp.universal_credit.means_test.student_income_disregard
        course_income = round_half_up(loan + grant)
        monthly_income = max_(0, course_income / max_(1, course_periods) - disregard)
        # Regulation 6 rounds the amount for each assessment period to the nearest penny.
        return round_half_up(monthly_income) * award_periods
