from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.child_maintenance_service._assessed_count import (
    is_assessed_count,
)


class child_maintenance_service_weekly_rate_available(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = False
    label = "Child Maintenance Service weekly rate available"
    documentation = (
        "Whether the facts supplied are enough to work out the nil, flat, "
        "reduced or basic rate. Only 2026 model snapshots are supported. "
        "False means unavailable, not no maintenance liability; the nil rate "
        "is available and zero."
    )
    reference = ("https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/1",)

    def formula(person, period, parameters):
        return False

    def formula_2026_01_01(person, period, parameters):
        route = person("child_maintenance_service_assessed_route", period)
        routes = route.possible_values
        gross = person("child_maintenance_service_assessed_gross_weekly_income", period)
        qualifying = person("child_maintenance_service_qualifying_children", period)
        other = person("child_maintenance_service_relevant_other_children", period)
        country = person.household("country", period)
        countries = country.possible_values
        in_great_britain = (
            (country == countries.ENGLAND)
            | (country == countries.WALES)
            | (country == countries.SCOTLAND)
        )
        income_known = np.isfinite(gross) & (gross >= 0) & is_assessed_count(other, 0)
        # A prescribed benefit or description sets the rate whatever the income.
        # Each route is named: an integer input can hold a code that names none.
        route_known = (
            ((route == routes.INCOME) & income_known)
            | (route == routes.FLAT_RATE_BENEFIT)
            | (route == routes.FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS)
            | (route == routes.NIL_RATE)
        )
        basic_rate = person(
            "child_maintenance_service_basic_rate_component_available", period
        )
        return basic_rate | (
            in_great_britain & is_assessed_count(qualifying, 1) & route_known
        )

    def formula_2027_01_01(person, period, parameters):
        # Later snapshots are not yet verified; the statute has not expired.
        return False
