from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class pays_scottish_income_tax(Variable):
    value_type = bool
    entity = Person
    label = "Whether the individual pays Scottish Income Tax rates"
    definition_period = YEAR
    documentation = (
        "For each year, supply this flag for everyone or no one. If anyone "
        "supplies it, Core treats missing values as false. Otherwise, Scottish "
        "taxpayer status follows the household's country unless the person "
        "declares Welsh taxpayer status from 2019 onwards. Scottish rates "
        "take precedence if both declarations are true."
    )

    def formula(person, period, parameters):
        country = person.household("country", period)
        countries = country.possible_values
        scottish = country == countries.SCOTLAND
        if period.start.year < 2019:
            return scottish
        # Read the declaration without calculating the other taxpayer flag.
        welsh = supplied_input(person, "pays_welsh_income_tax", period)
        return scottish if welsh is None else scottish & ~welsh
