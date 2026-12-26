from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    set_assessment_input,
)


class UCReclaimStage(Enum):
    ENDED_ON_EARNINGS = (
        "Single GB claimant's old award ended because of actual earnings"
    )
    FIRST_RECLAIM = (
        "Same single GB claimant's otherwise eligible first reclaim without a "
        "reg. 54A(5) exemption"
    )
    EXEMPT_FIRST_RECLAIM = (
        "Same single GB claimant's otherwise eligible first reclaim with a "
        "reg. 54A(5) exemption"
    )
    OTHER = "Unknown, or any other claimant or claim history"


class uc_reclaim_stage(Variable):
    value_type = Enum
    possible_values = UCReclaimStage
    default_value = UCReclaimStage.OTHER
    entity = BenUnit
    definition_period = MONTH
    set_input = set_assessment_input
    label = "Universal Credit claim history for a first consecutive reclaim"
    documentation = (
        "Supply two calendar-month assessment periods for the same single "
        "claimant in Great Britain. The stage declares those facts: the model "
        "doesn't check them against the household's other inputs. Write each "
        "month as 2022-07. For each, supply uc_reclaim_earnings, "
        "uc_reclaim_maximum_amount and uc_reclaim_work_allowance. Confirm no unearned income and no "
        "applicable floor with explicit zeros for uc_reclaim_unearned_income "
        "and uc_reclaim_minimum_income_floor in both months. "
        "Use ENDED_ON_EARNINGS for the month that would have been the final "
        "assessment period of an actual award. In the next month confirm a "
        "first reclaim with no intervening entitlement and continuing basic "
        "eligibility. Use EXEMPT_FIRST_RECLAIM if regulation 54A(5) applies "
        "at either date. Use OTHER for every other case, including unknown "
        "facts, a couple, Northern Ireland, a partner change, or a later claim."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/21/2022-07-01",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01",
    )

    def formula(benunit, period, parameters):
        # Eligibility and termination apply only in the month supplied.
        return benunit.filled_array(UCReclaimStage.OTHER)
