from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import after_childcare
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan import (
    complete_steps,
)
from policyengine_uk.variables.gov.dfe.student_support_contribution import (
    contribution_per_student,
)


class travel_grant(Variable):
    value_type = float
    entity = Person
    label = "Travel Grant"
    documentation = (
        "Student Finance England Travel Grant. "
        "This first-pass model reimburses eligible travel expenses above the published initial contribution, "
        "less the contribution left after grants for dependants. Long courses loans "
        "are not modelled. Placement status and eligible expenses "
        "must be provided explicitly because they are not recoverable from the survey."
    )
    definition_period = YEAR
    quantity_type = FLOW
    unit = GBP
    defined_for = "travel_grant_eligible"

    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.dfe.travel_grant
        expenses = person("travel_grant_eligible_expenses", period)
        household_income = person("travel_grant_household_income", period)
        # Schedule 4 paragraph 9(1) counts complete steps. The rate is
        # expressed as pounds deducted per pound of excess income.
        rate = p.income_reduction.rate
        step = 1 / rate if rate else float("inf")
        steps = complete_steps(household_income, p.income_reduction.threshold, step)
        contribution = contribution_per_student(
            person, period, parameters(period).gov.dfe, steps
        )
        assessed = person("student_support_contribution", period)
        if is_supplied_input(
            person, "student_support_contribution", period, assessed
        ) and not is_supplied_input(
            person, "travel_grant_household_income", period, household_income
        ):
            contribution = where(assessed > 0, assessed, contribution)
        # Reg 103(c)-(e). The first £50 of the allowance is protected.
        protected = parameters(period).gov.dfe.parents_learning_allowance.minimum
        learning = person("parents_learning_allowance_before_contribution", period)
        income_reduction = max_(
            0,
            after_childcare(person, period, contribution)
            - max_(0, learning - protected),
        )
        return max_(0, expenses - p.initial_contribution - income_reduction)
