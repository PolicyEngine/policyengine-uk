from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.universal_credit.income.uc_student_income import (
    uc_student_income_award_window,
)


class uc_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Reduction from income for Universal Credit"
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/22"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test
        earned_income = benunit("uc_earned_income", period)
        earned_income_reduction = p.reduction_rate * earned_income
        unearned_income_reduction = benunit("uc_unearned_income", period)
        maximum_credit = benunit("uc_maximum_amount", period)
        award_periods = np.clip(
            benunit("uc_assessment_periods_in_award", period), 0, MONTHS_IN_YEAR
        )
        regular_reduction = earned_income_reduction + unearned_income_reduction
        person = benunit.members
        if (
            "uc_student_income" not in p.income_definitions.unearned
            or is_supplied_input(
                benunit, "uc_unearned_income", period, unearned_income_reduction
            )
        ):
            return min_(
                maximum_credit, regular_reduction * (award_periods / MONTHS_IN_YEAR)
            )

        assessed_claimant = person("is_uc_assessed_claimant", period)
        student_income = person("uc_student_income", period) * assessed_claimant
        regular_reduction = regular_reduction - benunit.sum(student_income)

        first, count = uc_student_income_award_window(person, period)
        period_student_income = student_income / max_(1, count)
        period_maximum = maximum_credit / max_(1, award_periods)
        period_regular_reduction = regular_reduction / MONTHS_IN_YEAR
        reduction = 0.0
        for number in range(1, MONTHS_IN_YEAR + 1):
            in_course = (number >= first) & (number < first + count)
            student_reduction = benunit.sum(period_student_income * in_course)
            reduction = reduction + where(
                number <= award_periods,
                min_(period_maximum, period_regular_reduction + student_reduction),
                0,
            )

        # Keep the annual calculation when student income is absent or uniform.
        uniform = benunit.all(
            (student_income == 0)
            | (count == person.benunit("uc_assessment_periods_in_award", period))
        )
        return where(
            uniform,
            min_(
                maximum_credit,
                regular_reduction * (award_periods / MONTHS_IN_YEAR)
                + benunit.sum(student_income),
            ),
            reduction,
        )
