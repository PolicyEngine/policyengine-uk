from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_cap import uc_grace_period_share
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
    allocate_uc_reductions,
)


class uc_benefit_cap_reduction_after_floor(Variable):
    label = "UC benefit cap reduction applied"
    documentation = (
        "Benefit cap reduction actually taken off this benefit unit's "
        "Universal Credit award. Under current law this is "
        "uc_benefit_cap_reduction (the regulation 81 amount), bounded by the "
        "award: a cap reduction larger than the award takes the award to "
        "zero and no further. The cap takes nothing in the months a grace "
        "period covers (uc_benefit_cap_grace_period_months). "
        "Where a protected minimum floor binds, "
        "deductions are met first, up to the floor allowance, and this takes "
        "whatever allowance is left. benefit_cap_reduction reports this "
        "amount, the reduction DWP's benefit cap statistics record. "
        "uc_benefit_cap_reduction itself stays gross, because the deduction "
        "incidence (uc_has_deduction) reads it, and the floor is a reform to "
        "the award, not to the cap."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "claims_universal_credit"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.deductions
        # JRF's September 2026 example (standard allowance £98 a week, a £15
        # Fair Repayment Rate deduction, an £80 cap reduction, an 85% floor)
        # limits the total to £15. Meeting the deduction first, as here,
        # removes the whole cap reduction.
        _, cap_reduction = allocate_uc_reductions(
            benunit("universal_credit_pre_benefit_cap", period),
            benunit("uc_benefit_cap_reduction", period),
            benunit("uc_deduction_rate", period)
            * benunit("uc_standard_allowance", period)
            * benunit("uc_award_carries_deductions", period),
            benunit("uc_maximum_reduction", period),
            p.minimum_payable * MONTHS_IN_YEAR,
            uc_grace_period_share(benunit, period, parameters),
        )
        return cap_reduction
