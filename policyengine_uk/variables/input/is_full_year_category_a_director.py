from policyengine_uk.model_api import *


class is_full_year_category_a_director(Variable):
    label = "Full-year category A director, one employment (Class 1 NI, 2022–23 and 2023–24)"
    documentation = (
        "Declares directorship and category A throughout the tax year in one "
        "employment. The Class 1 calculations use an annual earnings period "
        "for employee contributions in 2022–23 and 2023–24 and employer "
        "contributions in 2022–23. Supply the declaration for each tax year "
        "it covers."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = False
    reference = [
        "https://www.gov.uk/employee-directors",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2022-to-2023",
        "https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2023-to-2024",
    ]

    def calculate_output(simulation, variable_name, period):
        """Use the declaration for the requested year."""
        return simulation.calculate(variable_name, period)
