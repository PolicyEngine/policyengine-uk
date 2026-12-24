from policyengine_uk.model_api import *


class child_maintenance_service_weekly_rate_after_shared_care_available(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = False
    label = "Child Maintenance Service weekly rate after shared care available"
    documentation = (
        "Whether the weekly rate is available and the nights of shared care are "
        "reported. False means unavailable, not no maintenance liability."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/8",
    )

    def formula(person, period, parameters):
        nights = person("child_maintenance_service_shared_care_nights", period)
        return person("child_maintenance_service_weekly_rate_available", period) & (
            nights >= 0
        )
