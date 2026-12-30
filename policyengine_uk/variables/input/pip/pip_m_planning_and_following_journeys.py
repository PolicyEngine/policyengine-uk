from policyengine_uk.model_api import *


class PIPPlanningAndFollowingJourneysDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Plans and follows the route of a journey unaided"
    B = "B. Needs prompting to undertake any journey, to avoid overwhelming psychological distress"
    C = "C. Cannot plan the route of a journey"
    D = "D. Cannot follow the route of an unfamiliar journey without another person, an assistance dog or an orientation aid"
    E = "E. Cannot undertake any journey because it would cause overwhelming psychological distress"
    F = "F. Cannot follow the route of a familiar journey without another person, an assistance dog or an orientation aid"


class pip_m_planning_and_following_journeys(Variable):
    label = "PIP mobility descriptor: planning and following journeys"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for mobility "
        "activity 1, planning and following journeys. Under regulation 7 it is the "
        "descriptor met on over half the days of the required period or, where "
        "several are, the one that scores the most points. Where none is, but "
        "descriptors that score points together cover over half the days, it is the "
        "one met on the most days, or the one of those that scores the most points if "
        "they tie. With no descriptor given, the activity scores nothing if another "
        "mobility activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPPlanningAndFollowingJourneysDescriptor
    default_value = PIPPlanningAndFollowingJourneysDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
