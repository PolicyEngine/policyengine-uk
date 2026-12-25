from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import award_category
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class pip_dl(Variable):
    label = "PIP (daily living)"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        pip_dl = parameters(period).gov.dwp.pip.daily_living
        category = award_category(person, period, "dl")
        annual = (
            select(
                [
                    category == PIPCategory.ENHANCED.index,
                    category == PIPCategory.STANDARD.index,
                    category == PIPCategory.NONE.index,
                ],
                [
                    pip_dl.enhanced,
                    pip_dl.standard,
                    0,
                ],
            )
            * WEEKS_IN_YEAR
        )
        return where(person("uses_adp", period), 0, annual)
