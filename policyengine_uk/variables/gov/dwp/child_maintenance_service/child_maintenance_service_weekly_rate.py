from policyengine_uk.model_api import *


class child_maintenance_service_weekly_rate(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = 0
    unit = GBP
    label = "Child Maintenance Service rate in pounds per week, before shared care"
    documentation = (
        "The nil, flat, reduced or basic rate under Schedule 1 paragraphs 2 to "
        "5, in pounds per week: the unrounded total for all this paying "
        "parent's qualifying children, before apportionment between the people "
        "who care for them and before shared care. It is a weekly snapshot, not "
        "an annual payment. Zero with availability false means not evaluated. "
        "It never replaces reported maintenance income or expenses and is not "
        "added to income or government spending."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/4",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/43",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/44",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/45",
    )

    defined_for = "child_maintenance_service_weekly_rate_available"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.child_maintenance_service
        route = person("child_maintenance_service_assessed_route", period)
        routes = route.possible_values
        gross = person("child_maintenance_service_assessed_gross_weekly_income", period)
        qualifying = person("child_maintenance_service_qualifying_children", period)
        other = person("child_maintenance_service_relevant_other_children", period)

        flat_rate = p.flat_rate.amount
        flat_rate_income = p.flat_rate.maximum_gross_weekly_income
        # Regulation 43's percentages already allow for relevant other children,
        # so paragraph 2(3)'s income reduction does not apply here.
        percentage = select(
            [qualifying == 1, qualifying == 2],
            [
                p.reduced_rate.one_qualifying_child.calc(other),
                p.reduced_rate.two_qualifying_children.calc(other),
            ],
            default=p.reduced_rate.three_or_more_qualifying_children.calc(other),
        )
        reduced_rate = flat_rate + percentage * (gross - flat_rate_income)
        return select(
            [
                route == routes.NIL_RATE,
                route == routes.FLAT_RATE_BENEFIT,
                route == routes.FLAT_RATE_BENEFIT_PARTNER_ALSO_PAYS,
                gross < p.nil_rate.gross_weekly_income_limit,
                gross <= flat_rate_income,
                gross < p.basic_rate.minimum_gross_weekly_income,
            ],
            [
                0,
                flat_rate,
                flat_rate * p.flat_rate.share_if_partner_also_pays,
                0,
                flat_rate,
                reduced_rate,
            ],
            default=person(
                "child_maintenance_service_basic_rate_weekly_component", period
            ),
        )
