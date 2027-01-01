from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import pre_september_periods


class uc_pre_september_periods(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "UC assessment periods before the September following age 16"
    documentation = (
        "The last qualifying period precedes the one containing 1 September "
        "(SI 2013/381, Schedule 1 paragraph 20). Counting periods ending "
        "in the tax year gives five for most claims and four for periods "
        "starting on the 2nd to 6th. The model uses five. "
        "With whole age and no birthday information, the "
        "household model places the birthday six months before 6 October. "
        "Data-built simulations retain the start-of-year status for all "
        "twelve periods because surveys generally lack exact birthdays. "
        "For a pupil aged 16 with £7,500 of eligible annual childcare, "
        "this gives £6,375 instead of £2,656.25 at 85% coverage."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/381/schedule/1/paragraph/20",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33",
    )

    def formula(person, period, parameters):
        return pre_september_periods(person, period)
