from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    person_variable_with_inputs,
)


class ni_class_4_on_carried_interest(Variable):
    value_type = float
    entity = Person
    label = "Class 4 contributions due to carried interest"
    documentation = (
        "The part of ni_class_4 that the person's carried interest adds, on "
        "top of their other profits. Universal Credit does not count carried "
        "interest as earnings, so it does not deduct this. It measures part "
        "of ni_class_4: do not add it to a National Insurance total."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/15"

    def formula(person, period, parameters):
        nil = np.zeros(person.count)
        if not (person("carried_interest_profits", period) > 0).any():
            return nil
        without = person_variable_with_inputs(
            person.simulation, period, {"carried_interest_profits": nil}, "ni_class_4"
        )
        return max_(0, person("ni_class_4", period) - without)
