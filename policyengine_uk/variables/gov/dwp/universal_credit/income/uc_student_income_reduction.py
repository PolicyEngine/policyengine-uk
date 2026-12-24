from policyengine_uk.model_api import *


def counted_student_income(benunit, period, parameters):
    """The student income that uc_unearned_income includes, per person."""
    p = parameters(period).gov.dwp.universal_credit.means_test
    person = benunit.members
    counted = "uc_student_income" in p.income_definitions.unearned
    return (
        counted
        * person("uc_student_income", period)
        * person("is_uc_assessed_claimant", period)
    )


class uc_student_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Reduction of the Universal Credit award for student income"
    documentation = (
        "The amount that student income takes off the year's Universal Credit "
        "award, before the benefit cap. Student income counts only in the "
        "assessment periods that uc_student_income_assessment_periods gives "
        "(Universal Credit Regulations 2013 reg. 68(1)), and it can take no "
        "more than the award in each (reg. 22(1)). So an award that student "
        "income ends in term time is still paid in the other periods. The "
        "model takes the family's other circumstances to be the same in every "
        "period. Where both members of a couple are students, it takes the "
        "shorter of their two sets of periods to fall within the longer."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/71",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test
        person = benunit.members
        student_income = counted_student_income(benunit, period, parameters)
        periods = np.clip(
            person("uc_student_income_assessment_periods", period), 1, MONTHS_IN_YEAR
        )
        income_in_each_period = student_income.astype(np.float64) / periods
        other_reduction = (
            p.reduction_rate * benunit("uc_earned_income", period)
            + benunit("uc_unearned_income", period)
            - benunit.sum(student_income)
        )
        award_in_each_period = (
            max_(0, benunit("uc_maximum_amount", period) - other_reduction)
            / MONTHS_IN_YEAR
        )
        return sum(
            min_(
                award_in_each_period,
                benunit.sum(income_in_each_period * (periods > number)),
            )
            for number in range(MONTHS_IN_YEAR)
        )
