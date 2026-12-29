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
        "is not a member of the benefit unit. The default is false. True "
        "covers the whole model year and no later one. If the placement goes "
        "on after the child turns 1, enter "
        "uc_is_foster_parent_or_new_friend_or_family_carer for the later "
        "years: it also lets a student foster parent claim. For a partial "
        "year model the periods separately with and without this status. If only one partner "
        "fosters and the other is nominated for their own children, enter "
        "uc_is_responsible_carer for both partners."
    )
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/89"
    definition_period = YEAR
    default_value = False
