from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import pip_category, with_descriptors
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class pip_m_category(Variable):
    label = "PIP (mobility) category"
    documentation = (
        "The PIP mobility award uses the person's latest category or "
        "points. A category takes precedence over points for the same year. "
        "Total points (`pip_m_points`) take precedence over activity points "
        "(`pip_m_activity_points`) and descriptors for that year. "
        "When someone else enters a category, this variable can read NONE "
        "for a person who left it out. Their own evidence still decides "
        "what `pip_m` pays. An entered NONE means no award unless the person "
        "has mobility descriptors or activity points for this or an earlier "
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
        p = parameters(period).gov.dwp.pip
        thresholds = p.mobility.points_thresholds
        category = pip_category(person, period, thresholds, "m")
        return with_descriptors(
            person,
            period,
            thresholds,
            "m",
            category,
            daily_thresholds=p.daily_living.points_thresholds,
        )
