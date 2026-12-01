from policyengine_uk.model_api import *


class smi_legacy_excess_income(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Income above the applicable amount for a nil legacy benefit claim"
    documentation = (
        "The weekly assessed income minus the weekly applicable amount, "
        "expressed as an annual amount by multiplying by 52. Supply this "
        "with the nil legacy benefit claim. Enter zero when income equals "
        "the applicable amount."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11/2026-04-06",
    )
