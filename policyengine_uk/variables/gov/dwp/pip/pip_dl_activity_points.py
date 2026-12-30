from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import activity_points


class pip_dl_activity_points(Variable):
    label = "PIP daily living points from the activity descriptors"
    documentation = (
        "The points of the descriptors given for the ten daily living activities, "
        "added up. Each activity's latest descriptor for this or an earlier "
        "year counts once, and an activity with none adds nothing. Someone whose "
        "award uses the Adult Disability Payment schedule is scored on that "
        "schedule. Points entered here for a person replace their descriptors "
        "for that and earlier years, and carry forward until they have a "
        "descriptor, or points entered here, for a later year. From the year of "
        "that descriptor the latest descriptor for each activity counts again, "
        "earlier ones included. The value is -1 if the person has neither "
        "descriptors nor points. It also reads -1 for a person left out in a "
        "year when points are entered here for someone else, but their award "
        "still counts their own. To enter a total that comes before the "
        "descriptors of the same year, use pip_dl_points."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    default_value = -1
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/5",
        "https://www.legislation.gov.uk/ssi/2022/54/schedule/1",
    )

    def formula(person, period, parameters):
        return activity_points(person, period, parameters, "dl")
