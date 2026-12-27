from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_household_income import (
    sponsor_assessment,
)


class adult_dependants_grant_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Adult Dependants' Grant"
    documentation = (
        "Whether the person is eligible for Adult Dependants' Grant under the England student-finance scheme. "
        "Regulation 47 needs prior-year adult residual and child net incomes, "
        "and Schedule 4 can split a contribution between awards. Until these "
        "are available the cutoff retains the original sponsor and unit proxy "
        "unless grant or loan household income is supplied. The model uses "
        "a separate non-partner adult income test, "
        "a higher-education default course proxy, and explicit inputs for hard-to-observe dependant-adult cases."
    )
    definition_period = YEAR
    defined_for = "would_claim_adult_dependants_grant"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.adult_dependants_grant
        country = person.household("country", period)
        in_england = country == country.possible_values.ENGLAND

        course_eligible = person("adult_dependants_grant_course_eligible", period)
        adult_eligible = person("adult_dependants_grant_adult_eligible", period)
        adult_receives_student_finance = person(
            "adult_dependants_grant_adult_receives_student_finance", period
        )
        household_income = person("adult_dependants_grant_household_income", period)
        # The loan's new parental assessment is not the dependants' income
        # in reg 47(1B). Preserve explicit assessments and the old fallback.
        if (
            not is_supplied_input(
                person,
                "adult_dependants_grant_household_income",
                period,
                household_income,
            )
            and supplied_input(person, "maintenance_loan_household_income", period)
            is None
        ):
            household_income, _, _ = sponsor_assessment(person, period, parameters)
        receives_postgraduate_loan = person(
            "adult_dependants_grant_receives_postgraduate_loan", period
        )

        return (
            in_england
            & course_eligible
            & adult_eligible
            & ~adult_receives_student_finance
            & ~receives_postgraduate_loan
            & (household_income < p.income_limit)
        )
