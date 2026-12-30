from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class adult_dependants_grant_adult_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Has an eligible dependant adult for Adult Dependants' Grant"
    documentation = (
        "Whether the student has a dependant adult who can qualify them for Adult Dependants' Grant. "
        "By default, the model treats co-resident couple students aged 25 or over as satisfying the partner rule, "
        "and counts an explicitly entered marriage or civil partnership at any age."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period

    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.dfe.adult_dependants_grant
        is_couple = person.benunit("is_couple", period) | person.benunit(
            "student_support_entered_couple", period
        )
        age = person("age", period)
        has_other_adult_dependant = person(
            "adult_dependants_grant_has_other_adult_dependant", period
        )
        other_adult_income = person("adult_dependants_grant_other_adult_income", period)

        # The couple may be the student's parents, not the student and a partner.
        claimant_or_partner = person("student_support_is_claimant_or_partner", period)
        # Compare the supplied family array before projecting to people.
        families = person.simulation.get_variable_population("is_married")
        entered_marriage = person.benunit("is_married", period) & is_supplied_input(
            families, "is_married", period, families("is_married", period)
        )
        # A family marriage alone cannot establish that the student is
        # married when another adult could be a parent's spouse. Count
        # named couples and disregard explicitly identified children.
        roles = person("is_claimant_or_partner", period)
        named = (
            is_supplied_input(person, "is_claimant_or_partner", period, roles)
            & roles
            & (person.benunit.sum(roles) == 2)
        )
        child = person("is_dependent_child_for_student_support", period)
        identified = child & is_supplied_input(
            person, "is_dependent_child_for_student_support", period, child
        )
        another_adult = person.benunit.any(
            (age >= 18) & ~claimant_or_partner & ~identified
        )
        entered_marriage &= named | ~another_adult
        partner_path = (
            is_couple
            & claimant_or_partner
            & (person.benunit.sum(claimant_or_partner) >= 2)
            & ((age >= 25) | entered_marriage)
        )
        other_adult_path = has_other_adult_dependant & (
            other_adult_income <= p.other_adult_income_limit
        )

        return partner_path | other_adult_path
