from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class student_support_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Income of a student's dependants for the grants for dependants"
    documentation = (
        "The income that regulation 47 of the Education (Student Support) "
        "Regulations 2011 sets against Parents' Learning Allowance and Adult "
        "Dependants' Grant: the residual income of the student's partner and "
        "any adult dependants and the net income of the dependent children, "
        "added together. The student's own income is not part of it. An "
        "unmarried partner counts only where the student is 25 or over (reg "
        "42(1)(h)). A partner's income is after relieved pension "
        "contributions, and a child's after Income Tax and National Insurance. "
        "The model uses this year's income in place of the prior financial "
        "year's, and adds the income entered "
        "for a non-partner adult dependant."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
    )

    def formula(person, period, parameters):
        # Add the exact pence that the stored 32-bit amounts stand for.
        income = exact_amount(person("net_income", period))
        claimant_or_partner = person("is_claimant_or_partner", period)
        # Reg 42(5): a partner's residual income is after relieved pension
        # contributions, which net_income is not.
        residual_income = max_(
            0, income - exact_amount(person("pension_contributions_relief", period))
        )
        couple_income = residual_income * claimant_or_partner
        # Reg 42(1)(h): a spouse or civil partner, or, for a student aged 25 or
        # over, someone living with them as one.
        partner_counts = claimant_or_partner & (
            person.benunit("is_married", period)
            | (
                person("age", period)
                >= parameters(period).gov.dfe.maintenance_loans.independent_student_age
            )
        )
        partner_income = person.benunit.sum(couple_income) - couple_income
        # Reg 42(2): a child's net income is after Income Tax and National
        # Insurance.
        child_net_income = max_(
            0,
            income
            - exact_amount(person("income_tax", period))
            - exact_amount(person("national_insurance", period)),
        )
        child_income = child_net_income * person(
            "is_dependent_child_for_student_support", period
        )
        children_income = person.benunit.sum(child_income) - child_income
        other_adult_income = person(
            "adult_dependants_grant_has_other_adult_dependant", period
        ) * max_(
            0, exact_amount(person("adult_dependants_grant_other_adult_income", period))
        )
        return partner_counts * partner_income + children_income + other_adult_income
