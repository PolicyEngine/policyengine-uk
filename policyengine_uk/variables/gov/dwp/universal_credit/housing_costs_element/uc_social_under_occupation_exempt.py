from policyengine_uk.model_api import *


class uc_social_under_occupation_exempt(Variable):
    value_type = bool
    entity = BenUnit
    label = "Exempt from the Universal Credit social under-occupation deduction"
    documentation = (
        "Supply an assessed exemption for the relevant assessment period "
        "under the shared ownership, equity-sharing or sanctuary scheme rules."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/uksi/2021/991/regulation/5/made",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/nisr/2021/248/regulation/4/made",
    )
