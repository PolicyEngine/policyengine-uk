from policyengine_uk.model_api import *
from policyengine_uk.utils.student_parents import (
    YOUNGEST_PARENT,
    is_parent_in_grandparents_family,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class student_support_is_claimant_or_partner(Variable):
    value_type = bool
    entity = Person
    label = "One of the benefit unit's couple, or its single adult, for student support"
    documentation = (
        "Whether the person is the benefit unit's claimant or partner, rather "
        "than a child living with parents. Two entered roles take priority, "
        "unless a student in the family has a child and is neither of the two. "
        "In a couple the two oldest adults count unless the parents live with "
        "grandparents. In that case only the younger generation of parents counts. "
        "In an entered marriage, an explicitly identified dependent child "
        "cannot displace the student's partner."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        age = person("age", period)
        two_oldest = person.get_rank(person.benunit, -age) < 2
        couple = person.benunit("is_couple", period) & two_oldest & (age >= 18)
        parent = is_parent_in_grandparents_family(person, period)
        roles = person("is_claimant_or_partner", period)
        # The grown child of an entered couple is no third adult, so the older
        # of the two is the spouse and not a grandparent.
        married = person.benunit("student_support_entered_couple", period)
        oldest_child = person.benunit.max(parent * age) - YOUNGEST_PARENT
        adult = (age >= 18) & ~(married & ~parent & (age <= oldest_child))
        inferred = where(
            person.benunit.any(parent) & (person.benunit.sum(adult) > 2),
            parent,
            roles | couple,
        )
        # A student with a child of their own can be listed under the claimants'
        # family. The claimants are then the student's parents.
        student_parent = parent & person("maintenance_loan_in_higher_education", period)
        named = (
            is_supplied_input(person, "is_claimant_or_partner", period, roles)
            & (person.benunit.sum(roles) == 2)
            & ~person.benunit.any(student_parent)
        )
        children = person("is_dependent_child_for_student_support", period)
        identified = children & is_supplied_input(
            person, "is_dependent_child_for_student_support", period, children
        )
        candidates = ~identified
        # Reg 42(1). Resolve an entered marriage only where excluding the
        # named children leaves the student and exactly one possible spouse.
        resolved = (
            married
            & person.benunit.any(identified)
            & (person.benunit.sum(candidates) == 2)
            & person.benunit.any(
                candidates & person("maintenance_loan_in_higher_education", period)
            )
        )
        return where(resolved, candidates, where(named, roles, inferred))
