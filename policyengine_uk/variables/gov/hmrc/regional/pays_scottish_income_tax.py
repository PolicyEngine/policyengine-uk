from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class pays_scottish_income_tax(Variable):
    value_type = bool
    entity = Person
    label = "Whether the individual pays Scottish Income Tax rates"
    definition_period = YEAR

    def formula(person, period, parameters):
        country = person.household("country", period)
        countries = country.possible_values
        scottish = country == countries.SCOTLAND
        if period.start.year < 2019:
            return scottish
        # Read the declaration without calculating the other taxpayer flag.
        welsh = supplied_input(person, "pays_welsh_income_tax", period)
        return scottish if welsh is None else scottish & ~welsh
