from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import pre_september_periods


class uc_pre_september_periods(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "UC assessment periods before the September following age 16"
    documentation = (
        "Count the periods starting in April to August when the boundary "
        "falls this year. With whole age and no birthday information, the "
        "household model places the birthday six months before 6 October."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/33",
    )

    def formula(person, period, parameters):
        return pre_september_periods(person, period)
