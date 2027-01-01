from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import award_category
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class receives_enhanced_pip_dl(Variable):
    label = "Receives enhanced PIP (daily living)"
    entity = Person
    definition_period = YEAR
    value_type = bool

    def formula(person, period, parameters):
        # As in pip_dl: no award below the minimum age, or where Adult
        # Disability Payment replaces PIP.
        old_enough = person("age", period) >= parameters(period).gov.dwp.pip.min_age
        enhanced = award_category(person, period, "dl") == PIPCategory.ENHANCED.index
        return enhanced & old_enough & ~person("uses_adp", period)
