from policyengine_uk.model_api import *


class war_disablement_pension_basic_weekly_rate_available(Variable):
    value_type = bool
    entity = Person
    label = "War Disablement Pension basic weekly rate is available"
    documentation = (
        "Whether supplied certified facts support the native weekly rate "
        "in the 2026 basic rate component. False indicates an unsupported "
        "component calculation, not a decision on final pension entitlement."
    )
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/uksi/2026/101/schedule/1/made"

    def formula(person, period, parameters):
        status = person("war_disablement_pension_basic_rate_support_status", period)
        return status == status.possible_values.SUPPORTED_WEEKLY
