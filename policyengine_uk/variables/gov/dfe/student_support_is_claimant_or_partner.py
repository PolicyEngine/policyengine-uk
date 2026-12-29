from policyengine_uk.model_api import *
from policyengine_uk.utils.student_parents import is_parent_in_grandparents_family
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class student_support_is_claimant_or_partner(Variable):
    value_type = bool
    entity = Person
    label = "One of the benefit unit's couple, or its single adult, for student support"
    documentation = (
        "Whether the person is the benefit unit's claimant or partner, rather "
        "than a child living with parents. Two entered roles take priority. "
        "For an entered marriage the two members marked as parents count, or else "
        "the two oldest of 16 or over. Otherwise in a couple the two oldest adults "
        "count unless the parents live with grandparents. In that case only the "
        "younger generation of parents counts."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        age = person("age", period)
        two_oldest = person.get_rank(person.benunit, -age) < 2
        couple = person.benunit("is_couple", period) & two_oldest & (age >= 18)
        parent = is_parent_in_grandparents_family(person, period)
        roles = person("is_claimant_or_partner", period)
        inferred = where(
            person.benunit.any(parent) & (person.benunit.sum(age >= 18) > 2),
            parent,
            roles | couple,
        )
        named = is_supplied_input(person, "is_claimant_or_partner", period, roles) & (
            person.benunit.sum(roles) == 2
        )
        # Beside a grandparent the two parents are the couple, not the two oldest.
        marked = person("is_parent", period)
        spouses = where(person.benunit.sum(marked) == 2, marked, two_oldest)
        return where(
            person.benunit("student_support_entered_couple", period),
            where(named, roles, spouses),
            inferred,
        )
