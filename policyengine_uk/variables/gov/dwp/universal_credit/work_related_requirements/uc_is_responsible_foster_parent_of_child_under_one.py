from policyengine_uk.model_api import *


class uc_is_responsible_foster_parent_of_child_under_one(Variable):
    value_type = bool
    entity = Person
    label = "Responsible foster parent of a child under 1, for Universal Credit"
    documentation = (
        "Whether the claimant is the responsible foster parent of a child "
        "under the age of 1: the only foster parent, or the member of a "
        "fostering couple nominated as responsible. Such a claimant is "
        "subject to no work-related requirements. An input: a foster child "
        "is not a member of the benefit unit. "
        "It applies only to the year it is entered for. Enter it again for "
        "any later year it is true of. If the placement continues after the "
        "child turns one, enter uc_is_foster_parent_or_new_friend_or_family_carer "
        "instead. This keeps the student exception while changing the work "
        "requirements. Set that input to false when it ceases to apply."
        " Only 2020-21 and 2021-22 retain the previous behaviour of carrying "
        "an earlier entry forward."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/89"
    definition_period = YEAR
    default_value = False
