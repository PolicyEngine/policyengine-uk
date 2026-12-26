from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.child_maintenance_service._assessed_count import (
    is_assessed_count,
)


class child_maintenance_service_basic_rate_component_available(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = False
    label = "Child Maintenance Service basic-rate component available"
    documentation = (
        "Whether this optional preliminary weekly component can be evaluated "
        "from confirmed GB 2012-scheme basic-route facts and explicit assessed "
        "income and child counts. Only 2026 model snapshots are currently "
        "supported; that software boundary is not statutory commencement or "
        "expiry. The assessed route INCOME confirms the basic route too, and a "
        "flat- or nil-rate route rules it out. False means unavailable, not no "
        "maintenance liability."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/3",
    )

    def formula(person, period, parameters):
        return False

    def formula_2026_01_01(person, period, parameters):
        confirmed = person(
            "child_maintenance_service_basic_rate_assessment_confirmed", period
        )
        route = person("child_maintenance_service_assessed_route", period)
        routes = route.possible_values
        # A reported route decides; a flat or nil route rules out the basic rate.
        basic_route = (route == routes.INCOME) | (
            confirmed & (route == routes.UNREPORTED)
        )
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
        p = parameters(period).gov.dwp.child_maintenance_service.basic_rate
        # The route boundary precedes paragraph 2(3)'s income reduction.
        return (
            basic_route
            & in_great_britain
            & np.isfinite(gross)
            & (gross >= p.minimum_gross_weekly_income)
            & is_assessed_count(qualifying, 1)
            & is_assessed_count(other, 0)
        )

    def formula_2027_01_01(person, period, parameters):
        # Later snapshots are not yet verified; the statute has not expired.
        return False
