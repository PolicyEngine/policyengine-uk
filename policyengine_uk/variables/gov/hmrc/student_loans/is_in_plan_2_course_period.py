from policyengine_uk.model_api import *


class is_in_plan_2_course_period(Variable):
    value_type = bool
    entity = Person
    label = "Still on the Plan 2 course, or completed or left it this tax year"
    documentation = (
        "Answer yes for each tax year in which a Plan 2 borrower is on the course "
        "the loan is for, and for the tax year in which they complete or leave it. "
        "Interest is then RPI plus 3 points at any income, before any cap. Since "
        "6 April 2016 the period for a part-time course ends no later than the tax "
        "year with the fourth anniversary of its start, so answer no for later "
        "years. The model can't work this out. It is no unless it is entered, and "
        "each tax year needs its own entry. It has no effect on other plans."
    )
    definition_period = YEAR
    default_value = False
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/21A",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/21A/2015-04-06",
    ]

    def formula(person, period, parameters):
        # The period ends, so an entry for one year must not carry over.
        return person.filled_array(False)
