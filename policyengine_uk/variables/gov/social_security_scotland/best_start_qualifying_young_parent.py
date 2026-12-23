from policyengine_uk.model_api import *


class best_start_qualifying_young_parent(Variable):
    label = "Qualifies for Best Start as a young parent or pregnant young person"
    documentation = (
        "Whether a claimant qualifies through the young-person route despite "
        "not receiving a qualifying benefit themselves. Enter this for an "
        "18- or 19-year-old parent or pregnant person for whom a parent or "
        "carer receives a qualifying child payment, or who meets the "
        "kinship-care condition. The model infers the under-18 route where "
        "the benefit unit's claimant or partner is under 18."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = (
        "https://www.mygov.scot/best-start-grant-best-start-foods/best-start-apply"
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.social_security_scotland.best_start_grant
        person = benunit.members
        claimant = person("is_claimant_or_partner", period)
        young = person("age", period) < p.benefit_exception_age_limit
        return benunit.any(claimant & young)
