from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import child_days
from policyengine_uk.variables.gov.dwp._tax_credit_rates import (
    days_in_tax_year,
    element_for_year,
)


def disabled_for_ctc(person, period):
    # The higher statutory amount is represented as the ordinary amount
    # plus the severe addition. Reported awards and the model's disability
    # flags are also accepted when the underlying benefit is unavailable.
    return (
        person("is_disabled_for_benefits", period)
        | person("is_severely_disabled_for_benefits", period)
        | person("is_blind", period)
        | (add(person, period, ["dla", "pip"]) > 0)
        | (person("child_disability_payment", period) > 0)
        | (person("adult_disability_payment", period) > 0)
    )


class CTC_disabled_child_element(Variable):
    value_type = float
    entity = BenUnit
    label = "CTC entitlement from disabled child elements"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/7",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/8",
    )
    unit = GBP

    def formula(benunit, period, parameters):
        person = benunit.members
        child_or_qualifying_young_person = person(
            "is_child_or_qualifying_young_person_for_child_tax_credit", period
        )
        disabled = disabled_for_ctc(person, period)
        is_disabled_child = child_or_qualifying_young_person & disabled
        durations = child_days(person, period, parameters)
        disabled_children = benunit.sum(
            is_disabled_child * durations
        ) / days_in_tax_year(period)
        elements = parameters(period).gov.dwp.tax_credits.child_tax_credit.elements
        # Until 5 April 2017 one individual element covered the child and the
        # disability (reg 7(4)), so its daily rate is rounded up once. This is
        # what the disability adds to it.
        individual = (
            0 if elements.disability_element_is_separate else elements.child_element
        )
        addition = element_for_year(
            individual + elements.dis_child_element, period
        ) - element_for_year(individual, period)
        return benunit("is_CTC_eligible", period) * addition * disabled_children
