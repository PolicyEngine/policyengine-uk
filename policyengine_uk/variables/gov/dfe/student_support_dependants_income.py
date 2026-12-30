from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import INCOME_SOURCES, assessed_component
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.student_parents import (
    YOUNGEST_PARENT,
    is_parent_in_grandparents_family,
)


class student_support_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Income of a student's dependants for the grants for dependants"
    documentation = (
        "The income that regulation 47 of the Education (Student Support) "
        "Regulations 2011 sets against Parents' Learning Allowance and Adult "
        "Dependants' Grant: the residual income of the student's partner and "
        "any adult dependants and the net income of the dependent children, "
        "added together. The student's own income is not part of it. A "
        "child's income is after the Income Tax and National Insurance payable "
        "on it (student_support_child_net_income), and includes "
        "maintenance paid to the student for them. The model "
        "uses income two years back when supplied, otherwise current income. "
        "For an approved changed-income assessment enter the assessed total."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
    )

    def formula_2015_01_01(person, period, parameters):
        claimant_or_partner = person("student_support_is_claimant_or_partner", period)
        is_child = (
            person("is_dependent_child_for_student_support", period)
            & ~claimant_or_partner
        )
        # In the grandparents' unit a younger adult can be the student's
        # sibling. Use the same minimum age gap as the loan assessment.
        parent = is_parent_in_grandparents_family(person, period)
        age = person("age", period)
        is_child &= ~person.benunit.any(parent) | (
            age <= person.benunit.max(parent * age) - YOUNGEST_PARENT
        )
        # Add the exact pence that the stored amounts stand for.
        child_income = (
            exact_amount(
                assessed_component(
                    person,
                    period,
                    "student_support_child_net_income",
                    (*INCOME_SOURCES, "maintenance_income", "lump_sum_income"),
                )
            )
            * is_child
        )
        # A student living with their parents has brothers and sisters there, not
        # children.
        children_income = where(
            claimant_or_partner,
            person.benunit.sum(child_income),
            0,
        )
        other_adult_income = person(
            "adult_dependants_grant_has_other_adult_dependant", period
        ) * max_(
            0,
            exact_amount(
                assessed_component(
                    person, period, "adult_dependants_grant_other_adult_income"
                )
            ),
        )
        return (
            exact_amount(person("student_support_partner_income", period))
            + children_income
            # Reg 42(4): maintenance paid to the student for a child is the
            # child's income.
            + max_(
                0,
                exact_amount(assessed_component(person, period, "maintenance_income")),
            )
            + other_adult_income
        )
