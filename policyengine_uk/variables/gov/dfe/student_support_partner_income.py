from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import INCOME_SOURCES, assessed_component
from policyengine_uk.utils.single_precision import exact_amount


class student_support_partner_income(Variable):
    value_type = float
    entity = Person
    label = "Partner's residual income for student support"
    documentation = (
        "The residual income of a student's partner (Education (Student "
        "Support) Regulations 2011 reg 42(5), Sch 4 paras 5(2) and 6): total "
        "income before any relief for trade losses, less relieved pension "
        "contributions (student_support_residual_income), and "
        "less a fixed amount where the partner is a student too. An unmarried "
        "partner counts only where the student is 25 or over (reg 42(1)(h)). "
        "The model uses this year's income when prior-year records are absent."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4",
    )

    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.dfe
        claimant_or_partner = person("student_support_is_claimant_or_partner", period)
        # Add the exact pence that the stored 32-bit amounts stand for.
        residual_income = max_(
            0,
            exact_amount(
                assessed_component(
                    person,
                    period,
                    "student_support_residual_income",
                    (*INCOME_SOURCES, "net_income", "adjusted_net_income"),
                )
            )
            - p.student_support_contribution.child_deduction
            * person("maintenance_loan_in_higher_education", period),
        )
        couple_income = where(claimant_or_partner, residual_income, 0)
        partner_counts = (
            claimant_or_partner
            & (
                person.benunit("is_couple", period)
                | person.benunit("student_support_entered_couple", period)
            )
            & (
                person.benunit("is_married", period)
                | (person("age", period) >= p.maintenance_loans.independent_student_age)
            )
        )
        partner_income = person.benunit.sum(couple_income) - couple_income
        return where(partner_counts, partner_income, 0)
