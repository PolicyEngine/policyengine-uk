from policyengine_uk.model_api import *


class oxford_council_tax_reduction_student_income(Variable):
    value_type = float
    entity = Person
    label = "Oxford Council Tax Reduction student income"
    documentation = (
        "The yearly student loan and grant income that Oxford City Council "
        "counts under Annex 8 of its scheme, whether or not the applicant "
        "receives Universal Credit. From a loan the council deducts "
        "£390 for books and equipment, £303 for travel and £10 a week. From a "
        "grant it deducts the £390 and £303 only if the student has no loan "
        "and could not get one. The council counts the most a student could "
        "borrow, or 30% of a postgraduate loan, as Universal Credit does "
        "(student_loan_counted_for_benefits). The model takes the grant from "
        "student_grant_counted_for_benefits. That leaves out some grants the "
        "council counts: most grants to a student who has a loan, and "
        "payments for books, equipment or travel to one who has none. It "
        "includes a parents' learning allowance or a care leaver's bursary "
        "if Universal Credit counts it, though the council ignores both. For "
        "a student with such a grant, set this variable directly. The model "
        "assumes 43 weeks for the £10 a week."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2025-26/3",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.oxford.council_tax_reduction.universal_credit.student_income
        loan = person("student_loan_counted_for_benefits", period)
        grant = person("student_grant_counted_for_benefits", period)
        expenses = p.books_and_equipment + p.travel
        loan_disregard = p.weekly_loan_disregard * p.loan_weeks
        return where(
            loan > 0,
            max_(0, loan - expenses - loan_disregard) + grant,
            max_(0, grant - expenses),
        )
