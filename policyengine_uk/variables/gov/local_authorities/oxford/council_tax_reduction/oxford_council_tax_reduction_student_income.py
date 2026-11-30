from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan import (
    maintenance_loan_excluding_special_support,
)


class oxford_council_tax_reduction_student_income(Variable):
    value_type = float
    entity = Person
    label = "Student income for Oxford Council Tax Reduction"
    documentation = (
        "Annual equivalent of the student income Oxford assesses under Annex 8. "
        "Oxford counts the available maintenance loan and applies its fixed "
        "books, equipment and travel deductions and a weekly loan disregard. "
        "Oxford counts Adult Dependants' Grant and Travel Grant for domestic "
        "placements. The model treats a Travel Grant for study abroad as a "
        "payment for residential study away. Oxford disregards Childcare Grant "
        "and Parents' Learning Allowance. The model supplies the yearly sum to "
        "the annual Appendix 3 income bands."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3#annex8",
        "https://www.gov.uk/travel-grants-students-england/eligibility",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.oxford.council_tax_reduction.student_income
        loan = maintenance_loan_excluding_special_support(
            person, period, parameters, max_(0, person("maintenance_loan", period))
        )
        travel_for_domestic_study = person("travel_grant", period) * ~person(
            "travel_grant_abroad_placement", period
        )
        grant = person("adult_dependants_grant", period) + travel_for_domestic_study

        fixed_disregard = p.books_and_equipment_disregard + p.travel_disregard
        loan_weeks = max_(0, person("oxford_student_loan_weeks", period))
        has_loan = loan > 0
        weekly_loan = max_(0, loan - fixed_disregard) / max_(1, loan_weeks)
        assessed_loan = max_(0, weekly_loan - p.weekly_loan_disregard) * loan_weeks
        assessed_grant = max_(0, grant - where(has_loan, 0, fixed_disregard))
        return assessed_loan + assessed_grant
