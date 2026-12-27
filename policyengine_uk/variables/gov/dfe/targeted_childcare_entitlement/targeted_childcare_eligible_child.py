from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import claimants


class targeted_childcare_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Targeted childcare eligibility before the birthday term test"
    documentation = (
        "Family means-tested eligibility or the individual route for a child "
        "who left care through a qualifying order. The award applies age, "
        "term and participation rules separately."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"

    def formula(person, period, parameters):
        family = person.benunit("targeted_childcare_entitlement_eligible", period)
        country = person.household("country", period)
        status = person("child_left_care_status", period)
        adopter = claimants(person, period) & person(
            "uc_is_adopter_in_first_year", period
        )
        # Where a child is marked as placed for adoption, that is the adopted one.
        placed = person("is_placed_for_adoption", period)
        assumed = (
            (person("age", period) < 4)
            & person.benunit.any(adopter)
            & (placed | ~person.benunit.any(placed))
        )
        left_care = (status == status.possible_values.YES) | (
            (status == status.possible_values.UNKNOWN) & assumed
        )
        return family | ((country == country.possible_values.ENGLAND) & left_care)
