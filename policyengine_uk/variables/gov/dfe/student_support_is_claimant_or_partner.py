from policyengine_uk.model_api import *


class student_support_is_claimant_or_partner(Variable):
    value_type = bool
    entity = Person
    label = "One of the benefit unit's couple, or its single adult, for student support"
    documentation = (
        "Whether the person is the benefit unit's claimant or partner, rather "
        "than a child living with parents. Where a couple's benefit unit has "
        "only two adults, both are the couple whatever their ages."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        adult = person("age", period) >= 18
        two_adults = person.benunit.sum(adult) == 2
        couple = person.benunit("is_couple", period) & two_adults & adult
        return person("is_claimant_or_partner", period) | couple
