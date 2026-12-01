from policyengine_uk.model_api import *


class smi_waiting_period_waived(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Waiting period waived for Support for Mortgage Interest"
    documentation = (
        "Whether a qualifying benefit award can receive Support for Mortgage "
        "Interest without serving the ordinary waiting period under a "
        "returning award or transition rule. Apply it only when the waiver "
        "covers each undated award for which the model uses it."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/8/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/9/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/21/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/8/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/9/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/21/2026-04-06",
    )
