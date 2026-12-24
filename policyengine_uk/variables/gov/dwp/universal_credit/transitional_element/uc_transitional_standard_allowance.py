from policyengine_uk.model_api import *


class uc_transitional_standard_allowance(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Standard allowance in an assessment period of a protected award"
    documentation = (
        "Enter the monthly standard allowance included in the assessment "
        "period that starts in this month, for every period of the award from "
        "the first. The model treats -1 as missing. It then gives no "
        "transitional element for that period or later ones, except that the "
        "first period has its initial amount in any case. The temporary "
        "modification of regulation 55 for the 2020 to 2021 uplift (SI "
        "2020/371 reg 3(3)) is not modelled."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/56",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return -1
