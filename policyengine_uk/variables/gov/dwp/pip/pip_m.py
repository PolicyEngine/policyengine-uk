from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import after_afip
from policyengine_uk.variables.gov.dwp.pip.pip_dl import pip_dl_before_overlap
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class pip_m(Variable):
    label = "PIP (mobility)"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        pip_m = parameters(period).gov.dwp.pip.mobility
        category = person("pip_m_category", period)
        annual = (
            select(
                [
                    category == PIPCategory.ENHANCED,
                    category == PIPCategory.STANDARD,
                    category == PIPCategory.NONE,
                ],
                [
                    pip_m.enhanced,
                    pip_m.standard,
                    0,
                ],
            )
            * WEEKS_IN_YEAR
        )
        care = pip_dl_before_overlap(person, period, parameters)
        return where(
            person("uses_adp", period),
            0,
            after_afip(person, period, annual, care, pip=True),
        )
