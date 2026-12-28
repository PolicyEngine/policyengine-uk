from policyengine_uk.model_api import *


class child_maintenance_service_basic_rate_weekly_component(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    default_value = 0
    unit = GBP
    label = "Child Maintenance Service basic-rate component in pounds per week"
    documentation = (
        "Unrounded aggregate Schedule 1 paragraph 2 basic/basic-plus component "
        "in pounds per week, before maintenance-arrangement adjustments, "
        "apportionment and shared care. It is a weekly snapshot, not an annual "
        "payment or final liability. Zero with availability false means not "
        "evaluated. This diagnostic never replaces reported maintenance income "
        "or expenses and is not added to income or government spending."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/ukpga/1991/48/schedule/1/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2012/2677/regulation/6",
    )

    defined_for = "child_maintenance_service_basic_rate_component_available"

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.child_maintenance_service.basic_rate
        gross = person("child_maintenance_service_assessed_gross_weekly_income", period)
        qualifying = person("child_maintenance_service_qualifying_children", period)
        other = person("child_maintenance_service_relevant_other_children", period)

        # Paragraph 10(3) caps income for the Schedule before paragraph 2(3).
        capped_income = min_(gross, p.gross_weekly_income_cap)
        adjusted_income = capped_income * (1 - p.other_children_reductions.calc(other))
        first_band = min_(adjusted_income, p.upper_band_threshold)
        excess_band = max_(adjusted_income - p.upper_band_threshold, 0)
        # Regulation 6 rounds a final decision, not this intermediate component.
        return first_band * p.first_band_rates.calc(
            qualifying
        ) + excess_band * p.excess_band_rates.calc(qualifying)
