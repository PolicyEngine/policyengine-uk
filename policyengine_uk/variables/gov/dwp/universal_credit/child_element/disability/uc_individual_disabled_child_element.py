from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (
    declares_for_part_of_year,
    is_paid_disability_benefit_all_year,
)


class uc_individual_disabled_child_element(Variable):
    value_type = float
    entity = Person
    label = "Universal Credit disabled child element"
    documentation = (
        "The lower disabled child amount, for a child or qualifying young "
        "person who is entitled to Disability Living Allowance, Personal "
        "Independence Payment, Child Disability Payment or Adult Disability "
        "Payment and does not get the higher amount "
        "(meets_uc_higher_disabled_child_condition). "
        "is_disabled_for_benefits also counts. Disability Living Allowance "
        "and Personal Independence Payment count if they are paid for the "
        "whole year: an award category stands for the whole year, and an "
        "amount without one counts from 52 weeks at the highest rate. They "
        "do not count for a family that entered one to three Tax-Free "
        "Childcare declaration periods, which have no dates, so the model "
        "can't weigh the award against the top-up for the same months. For "
        "that family enter is_disabled_for_benefits."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/24",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.elements.child.disabled
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        ) & ~person("is_uc_claimant", period)
        higher_condition = person("meets_uc_higher_disabled_child_condition", period)
        on_benefit = is_paid_disability_benefit_all_year(
            person, period, parameters, p.benefits
        ) & ~person.benunit.project(
            declares_for_part_of_year(person.benunit, period, parameters)
        )
        disabled = (
            on_benefit
            | person("is_disabled_for_benefits", period)
            | (person("child_disability_payment", period) > 0)
            | (person("adult_disability_payment", period) > 0)
        )
        return (child & disabled & ~higher_condition) * p.amount * MONTHS_IN_YEAR
