from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import activity_points


class pip_dl_activity_points(Variable):
    label = "PIP daily living points from the activity descriptors"
    documentation = (
        "The points of the descriptors given for the ten daily living activities, "
        "added up. Each activity's latest descriptor for this or an earlier "
        "year counts once, and an activity with none adds nothing. The value "
        "is -1 if the person has no daily living descriptor at all. Someone whose "
        "award uses the Adult Disability Payment schedule is scored on that "
        "schedule. To enter a total, use pip_dl_points."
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
