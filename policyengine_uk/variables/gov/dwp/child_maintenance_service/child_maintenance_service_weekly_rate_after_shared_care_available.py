from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.child_maintenance_service._assessed_count import (
    is_assessed_count,
)

# The nights are those of 12 months (regulation 46(2)), which can hold a leap day.
MOST_NIGHTS = 366


class child_maintenance_service_weekly_rate_after_shared_care_available(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = False
    label = "Child Maintenance Service weekly rate after shared care available"
    documentation = (
        "Whether the weekly rate is available and the nights of shared care are "
        "reported as a whole number that a year can hold. False means "
        "unavailable, not no maintenance liability."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/46",
    )

    def formula(person, period, parameters):
        nights = person("child_maintenance_service_shared_care_nights", period)
        return person(
            "child_maintenance_service_weekly_rate_available", period
        ) & is_assessed_count(nights, 0, MOST_NIGHTS)
