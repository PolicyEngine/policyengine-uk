from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import (
    claimants,
    true_this_year_or_before,
)


class targeted_childcare_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Targeted childcare eligibility before the birthday term test"
    documentation = (
        "Family means-tested eligibility, or a route of the child's own: "
        "Disability Living Allowance, an education, health and care plan, or "
        "care: a local authority in England or Wales looks after the child, or "
        "did until one of the three orders in child_left_care_status. The award "
        "also continues for a child who already took up a place. Age, term "
        "and participation rules apply separately."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"

    def formula(person, period, parameters):
        family = person.benunit("targeted_childcare_entitlement_eligible", period)
        country = person.household("country", period)
        status = person("child_left_care_status", period)
        # Leaving care through adoption is permanent, so the first year may be over.
        adopter = claimants(person, period) & true_this_year_or_before(
            person, "uc_is_adopter_in_first_year", period
        )
        # A child whom a local authority places for adoption stays looked after
        # until the order (Adoption and Children Act 2002 s. 18(3)). Where no child
        # is marked as placed, the young children of a claimant entered as a
        # first-year adopter, this year or before, are assumed to have been in care.
        placed = person("is_placed_for_adoption", period)
        assumed = (person("age", period) < 4) & (
            placed | (person.benunit.any(adopter) & ~person.benunit.any(placed))
        )
        care = (status == status.possible_values.YES) | (
            (status == status.possible_values.UNKNOWN)
            & (assumed | person("is_looked_after_child", period))
        )
        own_route = (
            care
            | (person("dla", period) > 0)
            | person("has_education_health_and_care_plan", period)
        )
        continuing = person("had_targeted_childcare_place", period)
        # Before SI 2018/146, UC alone sufficed (SI 2013/650 art. 2).
        # Preserve the historical annual estimate without a reported start.
        limits = parameters(period).gov.dfe.targeted_childcare_entitlement.income_limit
        reported = person("targeted_childcare_first_term", period) > 0
        if limits.assessment_periods.latest == 0 and np.any(reported):
            own_route = own_route | (
                reported & (person.benunit("universal_credit", period) > 0)
            )
        return family | (
            (country == country.possible_values.ENGLAND) & (own_route | continuing)
        )
