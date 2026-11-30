from policyengine_uk.model_api import *


class oxford_student_loan_weeks(Variable):
    value_type = int
    entity = Person
    label = "Oxford Council Tax Reduction study weeks for the maintenance loan"
    documentation = (
        "Number of weeks over which Annex 8 spreads the annual maintenance "
        "loan. Supply the weeks in the period of study for which the loan "
        "is paid. The annual model assumes 52 weeks without course timing."
    )
    definition_period = YEAR
    default_value = WEEKS_IN_YEAR
    reference = "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3#annex8"
