from policyengine_uk.model_api import *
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
        _, wtc_loss = period_reductions(
            benunit, period, parameters, reduction, wtc_only=True
        )
        CTC_maximum = whole_pence(benunit("CTC_maximum_rate", period))
        reduction_left = max_(0, reduction - wtc_loss)
        return max_(0, CTC_maximum - reduction_left) / 100
