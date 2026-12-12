from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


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
        # Inspect only supplied Welsh facts, without calculating the Welsh
        # variable: the two jurisdiction formulas therefore cannot cycle.
        held = person.simulation.get_holder("pays_welsh_income_tax").get_array(period)
        if held is not None and is_supplied_input(
            person, "pays_welsh_income_tax", period, held
        ):
            return scottish & ~held
        return scottish
