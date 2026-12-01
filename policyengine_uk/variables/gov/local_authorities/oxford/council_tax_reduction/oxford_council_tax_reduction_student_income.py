from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan import (
    maintenance_loan_excluding_special_support,
)


class oxford_council_tax_reduction_student_income(Variable):
    value_type = float
    entity = Person
    label = "Student income for Oxford Council Tax Reduction"
    documentation = (
        "Student income Oxford assesses under Annex 8 over the modelled year. "
        "Oxford spreads the maintenance loan over the weeks for which it is "
        "paid and deducts the fixed amounts for books, equipment and travel "
        "and the weekly loan disregard. It spreads included grants over their "
        "payment weeks and applies the fixed deductions where there is no "
        "maintenance loan."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "student_on_current_course"
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3#annex8",
        "https://www.gov.uk/travel-grants-students-england/eligibility",
    )

    def formula(person, period, parameters):
        loan, grant, loan_first, loan_weeks, grant_first, grant_weeks = (
            oxford_student_weekly_income(person, period, parameters)
        )
        return loan * min_(
            loan_weeks, max_(0, WEEKS_IN_YEAR + 1 - loan_first)
        ) + grant * min_(grant_weeks, max_(0, WEEKS_IN_YEAR + 1 - grant_first))


def oxford_student_weekly_income(person, period, parameters):
    """Return the assessed weekly rates and payment windows under Annex 8."""
    p = parameters(
        period
    ).gov.local_authorities.oxford.council_tax_reduction.student_income
    loan = person("available_student_maintenance_loan", period)
    actual_loan = supplied_input(person, "maintenance_loan", period)
    if actual_loan is not None:
        actual_maintenance = maintenance_loan_excluding_special_support(
            person, period, parameters, max_(0, actual_loan)
        )
        # An actual loan takes precedence over the deemed maximum.
        loan = where(actual_maintenance > 0, actual_maintenance, loan)

    travel = max_(
        0,
        person("travel_grant", period)
        - person("oxford_residential_study_travel_grant", period),
    )
    grant = (
        add(
            person,
            period,
            [
                "student_maintenance_grant",
                "student_grant_for_rent",
                "adult_dependants_grant",
            ],
        )
        + travel
    )

    fixed_disregard = p.books_and_equipment_disregard + p.travel_disregard
    loan_first = max_(1, person("oxford_student_loan_first_week", period))
    grant_first = max_(1, person("oxford_student_grant_first_week", period))
    loan_weeks = max_(0, person("oxford_student_loan_weeks", period))
    grant_weeks = max_(0, person("oxford_student_grant_weeks", period))
    active_course = person("student_on_current_course", period)
    weekly_loan = max_(
        0, (loan - fixed_disregard) / max_(1, loan_weeks) - p.weekly_loan_disregard
    )
    weekly_grant = max_(0, grant - where(loan > 0, 0, fixed_disregard)) / max_(
        1, grant_weeks
    )
    return (
        active_course * weekly_loan,
        active_course * weekly_grant,
        loan_first,
        loan_weeks,
        grant_first,
        grant_weeks,
    )
