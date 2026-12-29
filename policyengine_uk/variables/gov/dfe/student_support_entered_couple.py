from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class student_support_entered_couple(Variable):
    value_type = bool
    entity = BenUnit
    label = "Couple identified by marriage or two entered roles for student support"
    definition_period = YEAR

    def formula(benunit, period, parameters):
        married = benunit("is_married", period)
        roles = benunit.members("is_claimant_or_partner", period)
        return (
            married
            & is_supplied_input(benunit, "is_married", period, married)
            & (benunit.nb_persons() >= 2)
        ) | (
            (benunit.sum(roles) == 2)
            & is_supplied_input(
                benunit.members, "is_claimant_or_partner", period, roles
            )
        )
