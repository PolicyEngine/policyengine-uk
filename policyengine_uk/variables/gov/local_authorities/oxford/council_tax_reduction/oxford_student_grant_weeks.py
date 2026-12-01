from policyengine_uk.model_api import *


class oxford_student_grant_weeks(Variable):
    value_type = int
    entity = Person
    label = "Oxford Council Tax Reduction payment weeks for student grants"
    documentation = (
        "Number of weeks for which the included grants are paid. Oxford "
        "usually uses the period of study. Supply a different period where "
        "the grant covers one, including 52 or 53 weeks for dependant "
        "grants apportioned over that period."
    )
    definition_period = YEAR

    reference = "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3#annex8"

    def formula(person, period, parameters):
        return person("oxford_student_loan_weeks", period)
