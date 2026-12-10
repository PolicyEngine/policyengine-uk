from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import statutory_marriage_allowance_value


class marriage_allowance_if_income_conditions_met(Variable):
    value_type = float
    entity = Person
    label = "Marriage Allowance if the income conditions are met"
    documentation = (
        "The amount of personal allowance transferred to this person if they "
        "meet the income conditions (ITA 2007 s. 55B(2)(b) and (ba)). The "
        "allowance allocation can weigh a proposed transfer before the "
        "model decides whether the recipient meets those conditions."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/part/3/chapter/3A"
    unit = GBP

    def formula(person, period, parameters):
        # The gaining party is the other spouse or civil partner of the person
        # who elects (s. 55C(1)(a)), and receives what the elector gave up:
        # the transferable amount (s. 55B(3), (6)), or a supplied relinquished
        # amount. The model makes at most one elector; supplied amounts can
        # name two, and each then receives what the other gave up.
        spouse = person("is_marriage_allowance_spouse", period)
        elects = statutory_marriage_allowance_value(
            person, "makes_marriage_allowance_election", period
        )
        given_up = elects * statutory_marriage_allowance_value(
            person, "marriage_allowance_relinquished", period
        )
        return spouse * (person.benunit.sum(spouse * given_up) - given_up)
