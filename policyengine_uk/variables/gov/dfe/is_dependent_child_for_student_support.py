from policyengine_uk.model_api import *
from policyengine_uk.utils.student_parents import (
    YOUNGEST_PARENT,
    is_parent_in_grandparents_family,
)


def could_be_students_child(person, period):
    """In a grandparents' unit, distinguish the student's children from siblings."""
    parent = is_parent_in_grandparents_family(person, period)
    age = person("age", period)
    family = person.benunit
    couple = family("student_support_entered_couple", period) & (
        family.sum(age >= 18) == 2
    )
    student = (
        person("is_parent", period)
        & person("maintenance_loan_in_higher_education", period)
        & (person("is_claimant_or_partner", period) | parent)
    )
    parent_age = where(
        family.any(student), family.max(student * age), family.max(parent * age)
    )
    return couple | ~family.any(parent) | (age <= parent_age - YOUNGEST_PARENT)


def inferred_dependency(person, period):
    """Default when nobody has entered dependency for the year."""
    return (
        ~person("is_claimant_or_partner", period)
        & ~person("is_looked_after_child", period)
        & could_be_students_child(person, period)
    )


class is_dependent_child_for_student_support(Variable):
    """Dependent child of a student for student support in England.

    A dependent child is a child of the student or of their partner, or one the
    student has parental responsibility for, who is wholly or mainly
    financially dependent on the student (Education (Student Support)
    Regulations 2011 reg 42(1)). The regulations set no age limit; each grant
    applies its own (for example, Childcare Grant ages under reg 45(2)).

    Financial dependence is not observed, so the children and young persons in
    the student's benefit unit other than looked-after children stand in for it.
    """

    value_type = bool
    entity = Person
    label = "Dependent child for student support"
    documentation = (
        "The default excludes the claimant, partner and looked-after children. "
        "When a parent lives in the grandparents' benefit unit, only members "
        "at least 15 years younger than the eldest student parent count by "
        "default. Without a student parent, use the eldest younger-generation "
        "parent. The age test does not apply to an entered couple with no "
        "other adults. Enter dependency for everyone in the household for "
        "the year. If anyone there has an answer, omitted members read as no. "
        "A yes overrides the age test for eligibility but not for child income."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42"

    def formula(person, period, parameters):
        return inferred_dependency(person, period)
