from policyengine_uk.model_api import *


class uc_migration_first_assessment_start(Variable):
    value_type = date
    entity = BenUnit
    definition_period = YEAR
    unit = "date"
    default_value = date.min
    label = "First Universal Credit assessment period start after managed migration"
    documentation = (
        "Supply the actual start date (YYYY-MM-DD) in its calendar year, "
        "allowing for any backdating or later commencement. Supply the "
        "assessment amounts in the same year, using circumstances on the "
        "migration day, the day before entitlement starts. The claim date "
        "can differ from both dates. For a start on 5 January 2026, enter "
        "all facts under 2026. A date under another year gives no initial "
        "element."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/21",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/49",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/58",
    )

    def formula(benunit, period, parameters):
        # Only accept a date from this year's assessment record.
        return date.min
