from policyengine_uk.model_api import *


class uc_potential_listed_young_rent_payer(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = (
        "Household rent payer who could be listed as a child or qualifying young person"
    )

    def formula(person, period, parameters):
        claimant_or_partner = person("is_claimant_or_partner", period)
        return (
            person("uc_liable_for_qualifying_household_rent", period)
            & ~claimant_or_partner
            & (person("age", period) < 20)
            & person.benunit.any(claimant_or_partner)
        )
