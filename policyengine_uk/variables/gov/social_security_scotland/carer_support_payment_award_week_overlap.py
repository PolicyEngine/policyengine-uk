from policyengine_uk.model_api import *


class carer_support_payment_award_week_overlap(Variable):
    value_type = float
    entity = Person
    label = "Qualifying benefits paid in a Carer Support Payment award week"
    documentation = (
        "Supply the total qualifying overlap paid in an award week, keyed "
        "by the Sunday that begins the week. Exclude additional pension "
        "from each widow's benefit. A non-negative entry selects award-week "
        "accounting for that person and model year, from the first Sunday "
        "in April to the Saturday before the first Sunday of the next April. "
        "Include all qualifying overlaps and omit weeks with no overlap. "
        "Use zero to select award-week accounting when no overlaps were paid. "
        "Enter the underlying benefit receipts separately for income calculations."
    )
    definition_period = DAY
    default_value = -1
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/2",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
    )
