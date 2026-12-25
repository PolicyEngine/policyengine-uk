from policyengine_uk.model_api import *
from policyengine_uk.utils.disability_overlap import paid_after_overlap
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class receives_enhanced_pip_dl(Variable):
    label = "Receives enhanced PIP (daily living)"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        return (
            ~person("uses_adp", period)
            & paid_after_overlap(person, period, "pip_dl")
            & (person("pip_dl_category", period) == PIPCategory.ENHANCED)
        )
