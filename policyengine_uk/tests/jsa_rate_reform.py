"""Expose weekly JSA parameters to dated policy tests."""

from policyengine_core.periods import DAY
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk.entities import Person


class jsa_contrib_under_25_rate(Variable):
    value_type = float
    entity = Person
    definition_period = DAY
    label = "Weekly contributory JSA rate for a claimant under 25"

    def formula(person, period, parameters):
        return parameters(period.start).gov.dwp.JSA.contrib.amount_18_24


class jsa_contrib_25_or_over_rate(Variable):
    value_type = float
    entity = Person
    definition_period = DAY
    label = "Weekly contributory JSA rate for a claimant aged 25 or over"

    def formula(person, period, parameters):
        return parameters(period.start).gov.dwp.JSA.contrib.amount_over_25


class jsa_income_under_25_rate(Variable):
    value_type = float
    entity = Person
    definition_period = DAY
    label = "Weekly income-based JSA allowance for a single claimant aged 18 to 24"

    def formula(person, period, parameters):
        return parameters(period.start).gov.dwp.JSA.income.amount_18_24


class jsa_income_25_or_over_rate(Variable):
    value_type = float
    entity = Person
    definition_period = DAY
    label = "Weekly income-based JSA allowance for a single claimant aged 25 or over"

    def formula(person, period, parameters):
        return parameters(period.start).gov.dwp.JSA.income.amount_over_25


class jsa_income_adult_couple_rate(Variable):
    value_type = float
    entity = Person
    definition_period = DAY
    label = "Weekly income-based JSA allowance for an adult couple"

    def formula(person, period, parameters):
        return parameters(period.start).gov.dwp.JSA.income.couple


class expose_weekly_jsa_rates(Reform):
    """Add test variables that read the calendar-dated rates."""

    def apply(self):
        self.add_variable(jsa_contrib_under_25_rate)
        self.add_variable(jsa_contrib_25_or_over_rate)
        self.add_variable(jsa_income_under_25_rate)
        self.add_variable(jsa_income_25_or_over_rate)
        self.add_variable(jsa_income_adult_couple_rate)
