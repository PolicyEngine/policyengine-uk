from policyengine_uk.model_api import *


class uc_migration_maximum_amount(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Maximum monthly Universal Credit for the migration assessment"
    documentation = (
        "For nil indicative UC, enter the maximum before income deductions "
        "and the transitional element, in monthly pounds and pence for the "
        "calendar year the first assessment starts. Use the same "
        "assumptions as for the indicative award. Enter the monthly amount "
        "once. The model treats -1 or an amount only in another year as "
        "missing."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/8",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different year's assessment.
        return -1
