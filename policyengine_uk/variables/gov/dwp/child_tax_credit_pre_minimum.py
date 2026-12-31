from policyengine_uk.model_api import *
from policyengine_uk.utils.reform_roles import entered
from policyengine_uk.variables.gov.dwp._tax_credit_periods import (
    annual_child_element_days,
    child_ends,
)
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year
from policyengine_uk.variables.gov.dwp.tax_credits_reduction import period_reductions
from policyengine_uk.utils.single_precision import whole_pence


class child_tax_credit_pre_minimum(Variable):
    value_type = float
    entity = BenUnit
    label = "Child Tax Credit pre-minimum"
    documentation = "Child Tax Credit amount before the minimum tax credit is applied"
    defined_for = "would_claim_CTC"
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        # In whole pence, which the stored 32-bit amounts stand for.
        reduction = whole_pence(benunit("tax_credits_reduction", period))
        _, wtc_loss, fallback = period_reductions(
            benunit, period, parameters, reduction
        )
        CTC_maximum = whole_pence(benunit("CTC_maximum_rate", period))
        # Pair the annual taper with the annual child count. Keep any
        # directly supplied child element or maximum intact.
        if (
            np.any(fallback)
            and not entered(benunit, "CTC_child_element", period)
            and not entered(benunit, "CTC_maximum_rate", period)
        ):
            ends = child_ends(benunit.members, period, parameters)
            days = annual_child_element_days(benunit, period, parameters, ends)
            elements = parameters(period).gov.dwp.tax_credits.child_tax_credit.elements
            annual = element_for_year(elements.child_element, period, days)
            child = whole_pence(benunit("CTC_child_element", period))
            restore = fallback & benunit("is_CTC_eligible", period)
            CTC_maximum += where(restore, whole_pence(annual) - child, 0)
        reduction_left = max_(0, reduction - wtc_loss)
        return max_(0, CTC_maximum - reduction_left) / 100
