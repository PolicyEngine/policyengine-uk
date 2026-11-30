from policyengine_uk.model_api import *


class baseline_pension_credit_entitlement(Variable):
    label = "Baseline Pension Credit entitlement"
    documentation = (
        "Optional annual benefit-unit input with a default of zero. The Pension "
        "Credit freeze reads the baseline simulation’s award directly."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
