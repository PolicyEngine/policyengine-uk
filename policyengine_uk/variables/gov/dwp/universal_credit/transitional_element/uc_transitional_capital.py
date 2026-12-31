from policyengine_uk.model_api import *


class uc_transitional_capital(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Capital in an assessment period of a protected award"
    documentation = (
        "Enter the claimant's, or joint claimants' combined, capital in the "
        "assessment period that starts in this month, before the transitional "
        "disregard, for every period from the first. The disregard ends for "
        "good after a period with £16,000 or less. The model treats -1 as "
        "missing, and then gives no disregard for that period or later ones."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/51",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/52",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return -1
