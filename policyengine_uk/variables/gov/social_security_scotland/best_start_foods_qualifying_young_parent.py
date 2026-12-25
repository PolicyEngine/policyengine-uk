from policyengine_uk.model_api import *


class best_start_foods_qualifying_young_parent(Variable):
    label = "Qualifies for Best Start Foods as a young parent or pregnant young person"
    documentation = (
        "Whether a claimant qualifies without a qualifying benefit. Since 26 "
        "February 2024 dependent 18- and 19-year-olds qualify, as "
        "best_start_qualifying_young_parent records. Before then a dependant "
        "qualified, at any age, only where the person they depended on had a "
        "qualifying benefit within the income limits. No input records that, "
        "so for those years the model counts only the route for parents under "
        "18, which lasts until the child is one."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2019/193/regulation/7/2023-04-15",
        "https://www.legislation.gov.uk/ssi/2019/193/regulation/8/2023-04-15",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.social_security_scotland
        if p.best_start_foods.dependent_young_parents_qualify:
            return benunit("best_start_qualifying_young_parent", period)
        person = benunit.members
        claimant = person("is_claimant_or_partner", period)
        age_limit = p.best_start_grant.benefit_exception_age_limit
        return benunit.any(claimant & (person("age", period) < age_limit))
