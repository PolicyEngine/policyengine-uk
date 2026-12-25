from policyengine_uk.model_api import *


class best_start_foods_qualifying_young_parent(Variable):
    label = "Qualifies for Best Start Foods as a young parent or pregnant young person"
    documentation = (
        "Whether a claimant qualifies without a qualifying benefit. Until 26 "
        "February 2024 the claimant had to be under 18. Since then dependent "
        "18- and 19-year-olds qualify too, as "
        "best_start_qualifying_young_parent records."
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
