from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import award_category
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class pip_m(Variable):
    label = "PIP (mobility)"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        pip_m = parameters(period).gov.dwp.pip.mobility
        category = award_category(person, period, "m")
        annual = (
            select(
                [
                    category == PIPCategory.ENHANCED.index,
                    category == PIPCategory.STANDARD.index,
                    category == PIPCategory.NONE.index,
                ],
                [
                    pip_m.enhanced,
                    pip_m.standard,
                    0,
                ],
            )
            * WEEKS_IN_YEAR
        )
        return where(person("uses_adp", period), 0, annual)
