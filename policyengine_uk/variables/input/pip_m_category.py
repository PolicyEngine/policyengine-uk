from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import pip_category, with_descriptors
from policyengine_uk.variables.gov.dwp.pip.pip import PIPCategory


class pip_m_category(Variable):
    label = "PIP (mobility) category"
    documentation = "If you receive the mobility component of the Personal Independence Payment, you will be in one of the following categories: Standard or Enhanced. If you have entered activities, use zero total points (`pip_m_points`) to end the award. Otherwise select None for no award. Survey reported amounts should be converted to this category in the data pipeline. When not provided as input for the year, the category is derived from the person's latest `pip_m_points` for this or an earlier year, or their activity points (`pip_m_activity_points`, worked out from their latest descriptors or entered) if those are for a later year or no total is given, against the points thresholds in `gov.dwp.pip.mobility.points_thresholds`. A category supplied for an earlier year carries forward instead, unless the person has points for a later year than that category. A category given for one person in a year is stored for everyone in the simulation, with NONE for anyone not given one. So NONE beside a person's own mobility descriptors or activity points for that or an earlier year counts as not given, whether it was entered or not: their own latest evidence decides what `pip_m` pays, though this variable still reads NONE for that year. To say that such a person has no award, enter total points of 0 (`pip_m_points`) and no standard or enhanced category for the same year, which would come first. A person with total points but neither mobility descriptors nor activity points still gets NONE that year, so give every person's category, or none and use points."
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
            parameters,
            thresholds,
            "m",
            category,
            daily_thresholds=p.daily_living.points_thresholds,
        )
