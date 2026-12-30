from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import after_childcare
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input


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
        contribution = person("student_support_contribution", period)
        if is_supplied_input(
            person, "travel_grant_household_income", period, household_income
        ):
            excess = max_(
                0, exact_amount(household_income) - p.income_reduction.threshold
            )
            contribution = min_(
                parameters(period).gov.dfe.student_support_contribution.maximum,
                np.floor(np.round(excess * p.income_reduction.rate, 6)),
            )
        # Reg 103(c)-(e). The first £50 of the allowance is protected.
        protected = parameters(period).gov.dfe.parents_learning_allowance.minimum
        learning = person("parents_learning_allowance_before_contribution", period)
        remaining = max_(
            0,
            after_childcare(person, period, contribution)
            - max_(0, learning - protected),
        )
        # Keep the standalone travel assessment where no earlier grant
        # absorbs any contribution. Shared awards use complete Sch 4 steps.
        standalone = (
            max_(0, household_income - p.income_reduction.threshold)
            * p.income_reduction.rate
        )
        income_reduction = where(remaining < contribution, remaining, standalone)
        return max_(0, expenses - p.initial_contribution - income_reduction)
