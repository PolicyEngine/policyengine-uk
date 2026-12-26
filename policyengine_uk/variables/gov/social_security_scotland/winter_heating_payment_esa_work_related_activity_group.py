from policyengine_uk.model_api import *


class winter_heating_payment_esa_work_related_activity_group(Variable):
    label = "Income-related ESA claimant belongs to the work-related activity group"
    documentation = (
        "Whether the income-related ESA claimant was in the work-related "
        "activity group in the Winter Heating Payment qualifying week. The "
        "model has no general ESA award phase input for this group."
    )
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ssi/2023/16/regulation/4"
