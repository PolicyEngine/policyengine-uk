from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class student_support_entered_couple(Variable):
    value_type = bool
    entity = BenUnit
    label = "Couple identified by marriage or two entered roles for student support"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        person = benunit.members
        married = benunit("is_married", period)
        roles = person("is_claimant_or_partner", period)
        roles_entered = is_supplied_input(
            person, "is_claimant_or_partner", period, roles
        )
        claimants = benunit.sum(roles)
        # A married parent whose spouse lives elsewhere is not in a couple here
        # (reg. 42(1)(i)). A child under 16 can't be the spouse.
        spouse_can_be_here = (benunit.sum(person("age", period) >= 16) >= 2) & ~(
            roles_entered & (claimants == 1)
        )
        return (
            married
            & is_supplied_input(benunit, "is_married", period, married)
            & spouse_can_be_here
        ) | (roles_entered & (claimants == 2))
