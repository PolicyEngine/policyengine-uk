from policyengine_uk.model_api import *


class PIPReadingAndUnderstandingDescriptor(Enum):
    NOT_GIVEN = "No descriptor given"
    A = "A. Reads and understands written information unaided or with glasses or contact lenses"
    B = "B. Needs an aid or appliance other than glasses or contact lenses to read or understand written information"
    C = "C. Needs prompting to read or understand complex written information"
    D = "D. Needs prompting to read or understand basic written information"
    E = "E. Cannot read or understand signs, symbols or words at all"


class pip_dl_reading_and_understanding(Variable):
    label = "PIP daily living descriptor: reading and understanding signs, symbols and words"
    documentation = (
        "The one Schedule 1 descriptor that applies to the person for daily living "
        "activity 8, reading and understanding signs, symbols and words. Under "
        "regulation 7 it is the descriptor met on over half the days of the required "
        "period or, where several are, the one that scores the most points. Where "
        "none is, but descriptors that score points together cover over half the "
        "days, it is the one met on the most days, or the one of those that scores "
        "the most points if they tie. With no descriptor given, the activity scores "
        "nothing if another daily living activity has one."
    )
    entity = Person
    definition_period = YEAR
    value_type = Enum
    possible_values = PIPReadingAndUnderstandingDescriptor
    default_value = PIPReadingAndUnderstandingDescriptor.NOT_GIVEN
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/377/schedule/1",
        "https://www.legislation.gov.uk/uksi/2013/377/regulation/7",
    )
