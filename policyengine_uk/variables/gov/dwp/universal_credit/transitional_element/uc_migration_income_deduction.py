from policyengine_uk.model_api import *


class uc_migration_income_deduction(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Monthly income deduction for the Universal Credit migration assessment"
    documentation = (
        "For nil indicative UC, enter the full section 8(3) income "
        "deduction in monthly pounds and pence for the calendar year the "
        "first assessment starts. Include the excess over the maximum that "
        "uc_income_reduction omits. Exclude the benefit cap, debt "
        "repayments and sanctions. Enter the monthly amount once. The "
        "model treats -1 or an amount only in another year as missing."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/8",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different year's assessment.
        return -1
