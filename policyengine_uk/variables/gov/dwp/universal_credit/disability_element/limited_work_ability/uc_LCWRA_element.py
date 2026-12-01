from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import (
    other_member_of_single_claim,
)


def has_lcwra_claimant(benunit, period):
    """Whether at least one claimant has limited capability for work-related activity."""
    person = benunit.members
    claimant = person(
        "is_uc_assessed_claimant", period
    ) & ~other_member_of_single_claim(person, period)
    return benunit.any(claimant & person("uc_limited_capability_for_WRA", period))


class uc_LCWRA_element(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit limited capability for work-related-activity element"
    documentation = (
        "The amount an award includes because a claimant has limited "
        "capability for work and work-related activity. Only a claimant's "
        "limited capability counts (`is_uc_assessed_claimant`, less the "
        "other member of a single claim): a "
        "disabled child or qualifying young person gives the award the "
        "disabled child addition instead (`uc_individual_disabled_child_element`), "
        "and a partner who cannot be a joint claimant, so that the other "
        "member claims as a single person (reg. 3(3)), is not a claimant. "
        "Joint claimants who both have limited capability have one element."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Welfare Reform Act 2012 s. 12(2)(b)",
            href="https://www.legislation.gov.uk/ukpga/2012/5/section/12",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 27(1) and (4)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/27",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 36(3)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        ),
    ]

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.disabled
        # Reg. 27(1) and (4): include one element when either claimant qualifies.
        return has_lcwra_claimant(benunit, period) * p.amount * MONTHS_IN_YEAR
