from policyengine_uk.model_api import *


class uc_migration_total_legacy_amount(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    quantity_type = STOCK
    unit = GBP
    default_value = -1
    label = "Total monthly legacy amount at migration to Universal Credit"
    documentation = (
        "Enter the regulation 53 assessment in monthly pounds and pence "
        "for the calendar year the first assessment starts. Use "
        "representative monthly rates on the migration day, including the "
        "rules for sanctions, contributory awards, rent-free weeks and the "
        "benefit cap. Exclude Housing Benefit for specified or temporary "
        "accommodation where regulation 8(3) applies. Enter the monthly "
        "amount once. The model treats -1 or an amount only in another "
        "year as missing."
    )
    reference = "https://www.legislation.gov.uk/uksi/2014/1230/regulation/53"

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different year's assessment.
        return -1
