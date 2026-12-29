from policyengine_uk.model_api import *


class uc_migration_capital(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Capital on the migration day"
    documentation = (
        "Enter the claimant's, or joint claimants' combined, capital on the "
        "migration day, the day before the award starts. Enter it for the "
        "calendar year the first assessment period starts. A value under "
        "another year has no effect. The disregard applies only if it is more "
        "than £16,000. The model treats -1 as missing."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/51",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/52",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return -1
