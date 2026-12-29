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
        "than a child living with parents. Two entered roles take priority. "
        "In a couple the two oldest adults count unless the parents live with "
        "grandparents. In that case only the younger generation of parents counts. "
        "A partner whom an entered marriage shows is found as for benefits."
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
        adult = (age >= 18) & ~(married & (age <= oldest_child))
        inferred = where(
            person.benunit.any(parent) & (person.benunit.sum(adult) > 2),
            parent,
            roles | couple,
        )
        named = is_supplied_input(person, "is_claimant_or_partner", period, roles) & (
            person.benunit.sum(roles) == 2
        )
        return where(named, roles, inferred)
