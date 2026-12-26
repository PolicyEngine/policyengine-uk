from policyengine_uk.model_api import *


class uc_transitional_administrative_earnings_threshold(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Administrative earnings threshold for a protected award"
    documentation = (
        "Enter the monthly single or couple threshold that applied on the "
        "first day of the award (SI 2013/376 reg 99(6); SR 2016/216 reg "
        "97(14)) under the month of the first assessment period with an "
        "award. For assessment periods that start before 30 January 2023, "
        "enter each period's own threshold. The model treats -1 as missing. "
        "It is not needed when the first period has no earnings and no "
        "minimum income floor, or when the upper age limit is waived."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/57",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return -1
