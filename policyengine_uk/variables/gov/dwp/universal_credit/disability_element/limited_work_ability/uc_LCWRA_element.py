from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import (
    has_claimant_with_lcwra,
)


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
        "Joint claimants who both have limited capability have one element. "
        "When active rebalancing applies to an entered amount or wraps a "
        "reform's formula, a positive amount gives the claimant their cohort's "
        "rate. From 2026-27 to 2032-33 zero or a negative amount that is there "
        "when the simulation is built counts as £0 and does not reduce the "
        "rest of the award."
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
        # The scenario applies both regulation 36 rates through the data
        # projection. Section 2 of the UC Act 2025 has no such end date.
        # Import here because the scenario wraps this variable.
        from policyengine_uk.scenarios.uc_reform import (
            NEW_CLAIMANT_STATUS,
            REBALANCING_YEARS,
            _at_rebalancing_amounts,
        )

        uc = parameters(period).gov.dwp.universal_credit
        year = period.start.year
        if year > REBALANCING_YEARS[-1] and uc.rebalancing.active:
            return _at_rebalancing_amounts(
                benunit.simulation,
                year,
                has_claimant_with_lcwra(benunit, period),
                benunit(NEW_CLAIMANT_STATUS, period),
            )
        p = uc.elements.disabled
        # Reg. 27(1): the element is "in respect of the fact that a claimant
        # has limited capability for work and work-related activity". Reg.
        # 27(4)(a): "In the case of joint claimants, where each of them has
        # limited capability for work and work-related activity, the award is
        # only to include one LCWRA element".
        return has_claimant_with_lcwra(benunit, period) * p.amount * MONTHS_IN_YEAR
