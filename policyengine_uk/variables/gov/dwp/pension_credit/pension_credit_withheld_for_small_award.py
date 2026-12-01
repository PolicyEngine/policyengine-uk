from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.dwp._legacy_award_payee import (
    is_payee_of_couple_award,
)
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit import (
    pension_credit,
)


class pension_credit_withheld_for_small_award(Variable):
    label = "Pension Credit withheld under the small-award rule"
    documentation = (
        "A claimed award below the payment minimum is withheld unless the "
        "claimant receives another benefit payable with it. This flag identifies "
        "the reason for non-payment for schemes that deem the claimant in receipt."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/13",
        "https://www.legislation.gov.uk/nisr/2003/28/regulation/13",
    )

    def formula(benunit, period, parameters):
        if replaces_definition(benunit, pension_credit, period):
            return benunit.filled_array(False)
        p = parameters(period).gov
        baseline = benunit.simulation.baseline
        if p.contrib.freeze_pension_credit and baseline is not None:
            return baseline.populations["benunit"](
                "pension_credit_withheld_for_small_award", period
            )

        entitlement = benunit("pension_credit_entitlement", period)
        minimum = p.dwp.pension_credit.minimum_weekly_payment * WEEKS_IN_YEAR
        below_minimum = (entitlement > 0) & (
            entitlement < np.asarray(minimum, dtype=entitlement.dtype)
        )
        would_claim = benunit("would_claim_pc", period)
        couple_esa = benunit("claimant_or_partner_esa_income", period)
        withheld = below_minimum & would_claim & (couple_esa <= 0)
        if not np.any(withheld):
            return withheld

        person = benunit.members
        claimant = is_payee_of_couple_award(
            person,
            period,
            "pension_credit_reported",
            can_claim=person(
                "has_attained_state_pension_credit_qualifying_age", period
            ),
        )
        receives_other_benefit = benunit.any(
            claimant & person("receives_benefit_payable_with_pension_credit", period)
        )
        return withheld & ~receives_other_benefit
