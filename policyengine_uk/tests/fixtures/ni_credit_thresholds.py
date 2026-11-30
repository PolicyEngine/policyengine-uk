from policyengine_core.reforms import Reform
from policyengine_uk.model_api import GBP, YEAR, Person, Variable


class class_1_lower_earnings_limit(Variable):
    label = "Class 1 lower earnings limit per week"
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        return parameters(
            period
        ).gov.hmrc.national_insurance.class_1.thresholds.lower_earnings_limit


class class_2_small_profits_threshold(Variable):
    label = "Class 2 small profits threshold per year"
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        return parameters(
            period
        ).gov.hmrc.national_insurance.class_2.small_profits_threshold


class ni_credit_thresholds(Reform):
    def apply(self):
        self.add_variable(class_1_lower_earnings_limit)
        self.add_variable(class_2_small_profits_threshold)
