from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_student_own_pay import (
    without_own_pay,
)


def of_sponsor_benunit(person, period, benunit_amount):
    """An amount of each person's family, taken from the sponsor's, and whether
    the student is in that family."""
    household = person.household
    age = person("age", period)
    in_higher_education = person("maintenance_loan_in_higher_education", period)
    adult_index = person("adult_index", period)
    in_he = in_higher_education | person("in_HE", period)

    sponsor_candidate = np.logical_not(in_he) & (age >= 29)
    head_candidate = sponsor_candidate & (adult_index == 1)
    second_candidate = sponsor_candidate & (adult_index == 2)

    head_age = household.max(head_candidate * age)
    second_age = household.max(second_candidate * age)
    head_amount = household.sum(head_candidate * benunit_amount)
    second_amount = household.sum(second_candidate * benunit_amount)

    head_eligible = (head_age >= age + 10) & (head_age <= age + 35)
    second_eligible = (second_age >= age + 10) & (second_age <= age + 35)

    sponsor_amount = where(second_eligible, second_amount, head_amount)
    has_sponsor = in_higher_education & (head_eligible | second_eligible)
    in_sponsor_benunit = where(
        second_eligible,
        person.benunit.any(second_candidate),
        person.benunit.any(head_candidate),
    )
    return where(has_sponsor, sponsor_amount, 0), in_sponsor_benunit


def sponsor_benunit_income(person, period):
    """The sponsor's family income with all pay in it, and whether the student
    is in that family."""
    income = person("maintenance_loan_candidate_benunit_income", period)
    return of_sponsor_benunit(person, period, income)


class maintenance_loan_sponsor_income(Variable):
    value_type = float
    entity = Person
    label = "Maintenance loan sponsor income"
    documentation = (
        "Proxy sponsor income used for maintenance loan assessment. "
        "This captures the selected sponsor benefit unit's income, "
        "without the student's own pay where the student is in that benefit unit."
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        income, in_sponsor_benunit = sponsor_benunit_income(person, period)
        return where(
            in_sponsor_benunit, without_own_pay(person, period, income), income
        )
