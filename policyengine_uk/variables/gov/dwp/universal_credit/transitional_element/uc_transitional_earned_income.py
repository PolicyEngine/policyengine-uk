from policyengine_uk.model_api import *


class uc_transitional_earned_income(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Earned income in an assessment period of a protected award"
    documentation = (
        "Enter the claimant's, or joint claimants' combined, monthly earned "
        "income in the assessment period that starts in this month, before "
        "any work allowance. The model treats -1 as missing. It needs the "
        "first period's, and every later period's where the first reached the "
        "threshold. Where the upper age limit is waived, it needs those from "
        "the tenth period on. After a missing one it gives no protection, "
        "because it can't tell whether protection has ended."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/57",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return -1
