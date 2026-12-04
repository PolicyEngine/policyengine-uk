from policyengine_uk.model_api import *


class pays_welsh_income_tax(Variable):
    value_type = bool
    entity = Person
    label = "Whether the individual is a Welsh taxpayer"
    definition_period = YEAR
    documentation = (
        "Annual Welsh taxpayer status. Ordinary cases follow the household's "
        "country; supply an explicit status for statutory residence, day-count "
        "or parliamentary cases. Rate consumers preserve an explicit Scottish "
        "counterfactual when both declarations are supplied."
    )
    reference = "https://www.legislation.gov.uk/ukpga/2006/32/section/116E"

    def formula(person, period, parameters):
        if period.start.year < 2019:
            return False
        country = person.household("country", period)
        return country == country.possible_values.WALES
