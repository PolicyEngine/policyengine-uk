from policyengine_uk.model_api import *


class smi_qualifying_adaptation_loan_balance(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    label = "Qualifying disability adaptation loan balance for Support for Mortgage Interest"
    documentation = (
        "The benefit unit's share of the outstanding qualifying loan capital "
        "for necessary adaptations to its home to meet a disabled person's "
        "needs. Use the amount at the last statutory balance assessment."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11/2026-04-06",
    )
