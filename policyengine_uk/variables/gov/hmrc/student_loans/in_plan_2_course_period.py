from policyengine_uk.model_api import *


class in_plan_2_course_period(Variable):
    # A partially supplied input array needs a third value for omitted people.
    value_type = int
    entity = Person
    label = "In the Plan 2 course period this tax year (yes or no)?"
    documentation = (
        "Answer yes for each tax year in which a Plan 2 borrower is on the course "
        "the loan is for, and for the tax year in which they complete or leave it. "
        "Interest is then RPI plus 3 points at any income, before any cap, and no "
        "repayment is due. Since "
        "6 April 2016 the period for a part-time course ends no later than the tax "
        "year with the fourth anniversary of its start, so answer no for later "
        "years. Answer no after any course period ends. Without an answer the previous "
        "income-based estimate of the interest applies, and the borrower repays as if "
        "the course were over. Enter True (1) or False (0) each year. "
        "Leave it blank (-1 in arrays) if unknown. Also leave it blank for any "
        "tax year in which another rule sets the rate. That is so, for example, "
        "if the borrower pays off the loan, repays by direct debit under "
        "regulation 18, defers the loan for teacher training under regulation "
        "16(3) or lives abroad, or if the Student Loans Company charges the "
        "higher rate because it lacks their details. Other plans are unaffected."
    )
    definition_period = YEAR
    default_value = -1
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/15",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/21A",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/21A/2015-04-06",
    ]

    def formula(person, period, parameters):
        # The period ends, so an entry for one year must not carry over.
        return person.filled_array(-1)
