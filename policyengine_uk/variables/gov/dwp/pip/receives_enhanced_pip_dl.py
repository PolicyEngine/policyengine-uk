from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import afip
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class receives_enhanced_pip_dl(Variable):
    label = "Receives enhanced PIP (daily living)"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        overlap = afip(person, period) > 0
        paid = person("pip_dl", period) > 0
        return (
            ~person("uses_adp", period)
            & (~overlap | paid)
            & (person("pip_dl_category", period) == PIPCategory.ENHANCED)
        )
