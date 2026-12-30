from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan import (
    complete_steps,
)
from policyengine_uk.variables.gov.dfe.student_support_contribution import (
    contribution_shares,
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
        "From 2016 the model caps the grant contribution before sharing it "
        "between student partners assessed on the same income. It does not "
        "net off the loan contribution or earlier awards under regulation 103."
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
        # Schedule 4 paragraph 9(1) counts complete steps. The rate is
        # expressed as pounds deducted per pound of excess income.
        rate = p.income_reduction.rate
        step = 1 / rate if rate else float("inf")
        income_reduction = complete_steps(
            household_income, p.income_reduction.threshold, step
        )
        # Schedule 4 paragraphs 9(2), 9(4) and 10. Keep the earlier
        # assessment unchanged before the first verified schedule.
        if period.start.year >= 2016:
            shares = contribution_shares(person, period, dfe, household_income)
            capped = min_(income_reduction, dfe.student_support_contribution.maximum)
            income_reduction = capped / shares
        return max_(0, expenses - p.initial_contribution - income_reduction)
