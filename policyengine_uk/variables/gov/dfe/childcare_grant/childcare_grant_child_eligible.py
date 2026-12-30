from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class childcare_grant_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child is eligible for Childcare Grant"
    documentation = (
        "Whether a dependent child of the student satisfies the Childcare "
        "Grant age condition: under 15, or under 17 with special educational "
        "needs, immediately before the academic year begins."
    )
    definition_period = YEAR
    defined_for = "is_dependent_child_for_student_support"
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/45"

    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.dfe.childcare_grant.eligible_child.max_age
        has_sen = person("childcare_grant_child_has_special_educational_needs", period)
        max_age = where(has_sen, p.special_educational_needs, p.standard)
        age_eligible = person("age", period) < max_age
        foster = person("is_looked_after_child", period)
        dependency = "is_dependent_child_for_student_support"
        if not foster.any() or is_supplied_input(
            person, dependency, period, person(dependency, period)
        ):
            return age_eligible

        # Preserve existing grants. Only reconsider the dependency proxy
        # where counting all charges would have blocked the grant (reg 45).
        family = person.simulation.populations["benunit"]
        element = family("uc_childcare_element", period)
        if is_supplied_input(family, "uc_childcare_element", period, element):
            return age_eligible
        newly_unblocked = (
            (element == 0)
            & family("uc_childcare_element_claimed", period)
            & (family("uc_maximum_childcare_element_amount", period) > 0)
            & family.any(person("childcare_expenses", period) > 0)
        )
        return age_eligible & ~(foster & family.project(newly_unblocked))
