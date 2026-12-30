from policyengine_uk.model_api import *


class child_maintenance_service_weekly_rate_after_shared_care(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = 0
    unit = GBP
    label = "Child Maintenance Service rate in pounds per week, after shared care"
    documentation = (
        "The weekly rate after Schedule 1 paragraphs 7 and 8 reduce it for the "
        "nights each qualifying child stays with the paying parent. It is the "
        "unrounded total for everyone who cares for the children, before "
        "collection fees and any reduction for local authority care. Zero with "
        "availability false means not evaluated. It never replaces reported "
        "maintenance income or expenses and is not added to income or "
        "government spending."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/8",
    )

    defined_for = "child_maintenance_service_weekly_rate_after_shared_care_available"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.child_maintenance_service
        route = person("child_maintenance_service_assessed_route", period)
        routes = route.possible_values
        gross = person("child_maintenance_service_assessed_gross_weekly_income", period)
        qualifying = person("child_maintenance_service_qualifying_children", period)
        nights = person("child_maintenance_service_shared_care_nights", period)
        rate = person("child_maintenance_service_weekly_rate", period)

        benefit_route = (route == routes.FLAT_RATE_BENEFIT) | (
            route == routes.FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS
        )
        # Paragraph 7 covers the basic and reduced rates only. Every child stays
        # the same nights, so the sum over the people with care is the same as
        # one calculation for all the children.
        reduced = rate * (1 - p.shared_care.fractions.calc(nights)) - (
            qualifying * p.shared_care.further_reduction_per_child.calc(nights)
        )
        # Paragraph 7(7) limits the decrease; it never raises the rate.
        after_paragraph_7 = min_(
            rate, max_(reduced, p.shared_care.minimum_weekly_amount)
        )
        return select(
            [
                route == routes.NIL_RATE,
                benefit_route,
                gross <= p.flat_rate.maximum_gross_weekly_income,
            ],
            [
                rate,
                where(nights >= p.shared_care.flat_rate_minimum_nights, 0, rate),
                # Paragraph 8 leaves out a flat rate that income alone sets.
                rate,
            ],
            default=after_paragraph_7,
        )
