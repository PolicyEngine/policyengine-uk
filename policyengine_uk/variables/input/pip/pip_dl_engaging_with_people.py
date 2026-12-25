from policyengine_uk.model_api import *


class PIPEngagingWithPeopleDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Engages with other people unaided"
    B = "B. Needs prompting to engage with other people"
    C = "C. Needs social support to engage with other people"
    D = "D. Cannot engage with other people because of overwhelming psychological distress or a substantial risk of harm"


class pip_dl_engaging_with_people(Variable):
    label = "PIP daily living descriptor: engaging with other people face to face"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 9, engaging with other people face to face. Under regulation 7 it "
        "is the descriptor met on over half the days of the required period or, where "
        "several are, the one that scores the most points. Where none is, but "
        "descriptors that score points together cover over half the days, it is the "
        "one met on the most days, or the one of those that scores the most points if "
        "they tie. With no descriptor given, the activity scores nothing if another "
        "daily living activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPEngagingWithPeopleDescriptor
    default_value = PIPEngagingWithPeopleDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
