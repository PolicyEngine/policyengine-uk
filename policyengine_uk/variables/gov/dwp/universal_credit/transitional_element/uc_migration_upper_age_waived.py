from policyengine_uk.model_api import *


class uc_migration_upper_age_waived(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    default_value = False
    label = "Upper age limit waived on a migration claim from Working Tax Credit"
    documentation = (
        "True when the claimant, or both joint claimants, had reached the "
        "qualifying age for State Pension Credit and had Working Tax Credit "
        "but not State Pension Credit when the migration notice was issued. "
        "Enter it for the calendar year the first assessment period starts. A "
        "value under another year has no effect. A different earnings test "
        "then ends protection: earnings below 16 hours a week at the National "
        "Living Wage for three periods running, and never in the first "
        "twelve."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/56",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/60A",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/57",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/61A",
    )

    def formula(benunit, period, parameters):
        # Suppress automatic carry-over of a different period's fact.
        return False
