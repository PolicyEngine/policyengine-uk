from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import child_days
from policyengine_uk.variables.gov.dwp._tax_credit_rates import (
    days_in_tax_year,
    element_for_year,
)


class CTC_severely_disabled_child_element(Variable):
    value_type = float
    entity = BenUnit
    label = "CTC entitlement from severely disabled child elements"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/21/section/9",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/7",
        "https://www.legislation.gov.uk/uksi/2002/2008/regulation/8",
    )
    unit = GBP
    defined_for = "is_CTC_eligible"

    def formula(benunit, period, parameters):
        person = benunit.members
        child_or_qualifying_young_person = person(
            "is_child_or_qualifying_young_person_for_child_tax_credit", period
        )
        is_severely_disabled_for_benefits = person(
            "is_severely_disabled_for_benefits", period
        )
        is_severely_disabled_child = (
            child_or_qualifying_young_person & is_severely_disabled_for_benefits
        )
        durations = child_days(person, period, parameters)
        severely_disabled_children = benunit.sum(
            is_severely_disabled_child * durations
        ) / days_in_tax_year(period)
        elements = parameters(period).gov.dwp.tax_credits.child_tax_credit.elements
        # The law has one rate for a severely disabled child, which includes the
        # disabled child rate and, until 5 April 2017, the individual element
        # (reg 7(4) and (5)). Its daily rate is rounded up once. This is what
        # severe disability adds to the rate for a disabled child.
        disabled = elements.dis_child_element + (
            0 if elements.disability_element_is_separate else elements.child_element
        )
        addition = element_for_year(
            disabled + elements.severe_dis_child_element, period
        ) - element_for_year(disabled, period)
        return addition * severely_disabled_children
