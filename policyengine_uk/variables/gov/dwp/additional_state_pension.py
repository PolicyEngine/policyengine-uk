from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import ADDITIONAL, state_pension_component


class additional_state_pension(Variable):
    label = "additional State Pension"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/150",
        "https://www.legislation.gov.uk/ukpga/1992/5/section/151A",
        "https://www.legislation.gov.uk/uksi/2026/148/article/4/made",
        "https://www.legislation.gov.uk/uksi/2026/148/article/6/made",
    )

    def formula(person, period, parameters):
        return state_pension_component(person, period, parameters, ADDITIONAL)
