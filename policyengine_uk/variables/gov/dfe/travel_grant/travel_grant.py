from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_rows
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan import (
    complete_steps,
)
from policyengine_uk.variables.gov.dfe.parents_learning_allowance.parents_learning_allowance import (
    childcare_grant_for_contribution,
    learning_allowance_terms,
)
from policyengine_uk.variables.gov.dfe.student_support_contribution import (
    contribution_shares,
    income_assessed_alone,
)


class travel_grant(Variable):
    value_type = float
    entity = Person
    label = "Travel Grant"
    documentation = (
        "Student Finance England Travel Grant. "
        "This first-pass model reimburses eligible travel expenses above the published initial contribution, "
        "reduced for household income above the published threshold. Placement status and eligible expenses "
        "must be provided explicitly because they are not recoverable from the survey. "
        "From 2015, partners who both qualify and are assessed together each "
        "pay half their own capped contribution, even if their assessments differ, "
        "as the Student Loans Company's guidance does (Assessing financial "
        "entitlement 2025/26, section 5.5.3). "
        "Without a course start date the model keeps the continuing-course rules "
        "even for new courses starting from January 2027 (SI 2026/858). "
        "Only the contribution left after grants for dependants reduces travel "
        "expenses (regulation 103). The long courses loan is not modelled."
    )
    definition_period = YEAR
    quantity_type = FLOW
    unit = GBP
    defined_for = "travel_grant_eligible"

    def formula_2015(person, period, parameters):
        dfe = parameters(period).gov.dfe
        p = dfe.travel_grant
        expenses = person("travel_grant_eligible_expenses", period)
        household_income = person("travel_grant_household_income", period)
        # Schedule 4 paragraphs 3(4) and 10.
        shares, alone = contribution_shares(person, period, dfe)
        household_income = income_assessed_alone(
            person,
            period,
            parameters,
            household_income,
            alone,
            ["travel_grant_household_income"],
        )
        # Schedule 4 paragraph 9(1) counts complete steps. The rate is
        # expressed as pounds deducted per pound of excess income.
        rate = p.income_reduction.rate
        step = 1 / rate if rate else float("inf")
        income_reduction = complete_steps(
            household_income, p.income_reduction.threshold, step
        )
        # Schedule 4 paragraphs 9(2) and 9(4).
        capped = min_(income_reduction, dfe.student_support_contribution.maximum)
        income_reduction = capped / shares
        if np.any(income_reduction > 0):
            used = contribution_used_by_dependants(person, period, parameters)
            income_reduction = max_(0, income_reduction - used)
        return max_(0, expenses - p.initial_contribution - income_reduction)


def contribution_used_by_dependants(person, period, parameters):
    """Regulation 103(a) to (c), in pounds even if Travel Grant uses another scale."""
    contribution = person("student_support_contribution", period)
    if not np.any(contribution > 0):
        return contribution
    adult = person("adult_dependants_grant_before_contribution", period)
    childcare = childcare_grant_for_contribution(person, period)
    # An allowance that is due is never below £50, so £0 entered means none.
    name = "parents_learning_allowance"
    none = supplied_rows(person, name, period) & (person(name, period) <= 0)
    eligible = person("parents_learning_allowance_eligible", period) & ~none
    available = adult + childcare
    if np.any(eligible):
        allowance, protected = learning_allowance_terms(person, period, parameters)
        available = available + where(eligible, max_(0, allowance - protected), 0)
    return min_(contribution, available)
