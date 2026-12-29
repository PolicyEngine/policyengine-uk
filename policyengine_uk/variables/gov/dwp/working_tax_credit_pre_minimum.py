from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence


class working_tax_credit_pre_minimum(Variable):
    value_type = float
    entity = BenUnit
    label = "Working Tax Credit pre-minimum"
    documentation = "Working Tax Credit amount before the minimum tax credit is applied"
    defined_for = "would_claim_WTC"
    definition_period = YEAR
    unit = GBP

    def formula(benunit, period, parameters):
        # In whole pence, which the stored 32-bit amounts stand for.
        maximum = whole_pence(benunit("WTC_maximum_rate", period))
        reduction = whole_pence(benunit("tax_credits_reduction", period))
        return max_(0, maximum - reduction) / 100
