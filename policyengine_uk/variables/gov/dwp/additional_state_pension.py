from policyengine_uk.model_api import *
from policyengine_uk.utils.category_d_state_pension import assessed_category_d_mode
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
        assessed = assessed_category_d_mode(person, period)
        assessed_amount = max_(
            person("category_d_state_pension_assessed_additional", period), 0
        )
        if np.all(assessed):
            return assessed_amount

        reported_amount = state_pension_component(
            person, period, parameters, ADDITIONAL, applies=~assessed
        )
        return where(assessed, assessed_amount, reported_amount)
