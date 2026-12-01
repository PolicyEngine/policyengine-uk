from policyengine_uk.model_api import *


class smi_completed_legacy_benefit_weeks(Variable):
    value_type = int
    entity = BenUnit
    definition_period = YEAR
    label = "Completed legacy benefit weeks for Support for Mortgage Interest"
    documentation = (
        "The number of consecutive weeks for which the benefit unit has "
        "already met the legacy benefit entitlement condition at the start "
        "of the modelled tax year. Include weeks that count under the "
        "relevant legacy benefit linking rule. A nil award based on income "
        "does not itself count towards the qualifying period."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/2/2026-04-06",
    )
