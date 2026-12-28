from policyengine_uk.model_api import *
from policyengine_uk.utils.student_parents import is_parent_in_grandparents_family


class student_support_is_claimant_or_partner(Variable):
    value_type = bool
    entity = Person
    label = "One of the benefit unit's couple, or its single adult, for student support"
    documentation = (
        "Whether the person is the benefit unit's claimant or partner, rather "
        "than a child living with parents. In a couple's benefit unit the "
        "two oldest adults count unless the parents live with grandparents. "
        "In that case only the younger generation of parents counts."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        age = person("age", period)
        two_oldest = person.get_rank(person.benunit, -age) < 2
        couple = person.benunit("is_couple", period) & two_oldest & (age >= 18)
        parent = is_parent_in_grandparents_family(person, period)
        return where(
            person.benunit.any(parent) & (person.benunit.sum(age >= 18) > 2),
            parent,
            person("is_claimant_or_partner", period) | couple,
        )
