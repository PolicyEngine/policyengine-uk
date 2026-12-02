from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_has_non_dependant import (
    housing_benefit_has_resident_non_dependant,
)


def housing_benefit_has_premium_blocker(benunit, period, qualifying, age_cutoff):
    """Check the residence condition in Sch 3 para 14(2) and (4)."""
    person = benunit.members
    eligible = (
        (person("age", period) >= age_cutoff)
        & ~qualifying
        & ~person("is_blind", period)
    )
    return housing_benefit_has_resident_non_dependant(benunit, period, eligible)


class housing_benefit_severe_disability_premium_applies(Variable):
    value_type = bool
    entity = BenUnit
    label = "Severe disability premium conditions met (Housing Benefit)"
    documentation = (
        "Whether the claimant is a severely disabled person for the Housing "
        "Benefit severe disability premium: the claimant (and any partner) "
        "receives a qualifying disability benefit, and no non-dependant aged "
        "18 or over normally resides with them, other than one who receives "
        "a qualifying benefit or is blind. The shared-rate exemption and "
        "cash premium use the same Housing Benefit residence test. A "
        "partner who is blind and receives no qualifying benefit is "
        "treated as not being the claimant's partner, so the claimant is "
        "tested as a single person. The cash premium also applies the "
        "carer-benefit conditions."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.severe_disability_premium
        person = benunit.members
        qualifying = add(person, period, p.qualifying_benefits) > 0
        claimant_or_partner = person("is_claimant_or_partner", period)
        blind = person("is_blind", period)
        # Sch 3 para 14(2)(a)(i), (b)(i)-(ii): every claimant or partner
        # receives a qualifying benefit. Para 14(3) (pension age: Sch 3 para
        # 6(3)): a partner who does not, and is blind, is treated as not
        # being the claimant's partner, so the other member is tested as a
        # single claimant under (2)(a) and must receive one.
        all_qualify = benunit.all(
            qualifying | blind | ~claimant_or_partner
        ) & benunit.any(claimant_or_partner & qualifying)
        age_cutoff = parameters(
            period
        ).gov.dwp.disability_premia.severe_non_dependant_age
        blocked = housing_benefit_has_premium_blocker(
            benunit, period, qualifying, age_cutoff
        )
        return all_qualify & ~blocked
