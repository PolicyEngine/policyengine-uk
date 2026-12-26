from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class pays_welsh_income_tax(Variable):
    value_type = bool
    entity = Person
    label = "Whether the individual is a Welsh taxpayer"
    definition_period = YEAR
    documentation = (
        "For each year, supply this flag for everyone or no one. If anyone "
        "supplies it, Core treats missing values as false. Otherwise, from "
        "2019, Welsh taxpayer status follows the household's country unless "
        "the person declares Scottish taxpayer status. Supply an explicit "
        "status for statutory residence, day-count or parliamentary cases. "
        "Scottish rates take precedence if both declarations are true."
    )
    reference = "https://www.legislation.gov.uk/ukpga/2006/32/section/116E"

    def formula(person, period, parameters):
        if period.start.year < 2019:
            return False
        country = person.household("country", period)
        welsh = country == country.possible_values.WALES
        scottish = supplied_input(person, "pays_scottish_income_tax", period)
        return welsh if scottish is None else welsh & ~scottish
