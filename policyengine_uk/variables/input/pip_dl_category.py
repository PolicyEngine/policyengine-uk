from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import pip_category, with_descriptors
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class pip_dl_category(Variable):
    label = "PIP (daily living) category"
    documentation = (
        "The PIP daily living award uses the person's latest category or "
        "points. A category takes precedence over points for the same year. "
        "Total points (`pip_dl_points`) take precedence over activity points "
        "(`pip_dl_activity_points`) and descriptors for that year. "
        "When someone else enters a category, this variable can read NONE "
        "for a person who left it out. Their own evidence still decides "
        "what `pip_dl` pays. An entered NONE means no award unless the person "
        "has daily living descriptors or activity points for this or an earlier "
        "year. In that case NONE is ignored. To end the award, enter zero "
        "total points without a standard or enhanced category for that year. "
        "Convert survey amounts to categories in the data pipeline."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPCategory
    default_value = PIPCategory.NONE

    def formula(person, period, parameters):
        thresholds = parameters(period).gov.dwp.pip.daily_living.points_thresholds
        category = pip_category(person, period, thresholds, "dl")
        return with_descriptors(person, period, thresholds, "dl", category)
