from policyengine_uk.model_api import *


class another_carer_has_young_carer_grant(Variable):
    label = "Another young carer has the Young Carer Grant for the same person"
    documentation = (
        "Whether another person has had Young Carer Grant in the past year for "
        "someone this person cares for, such as a brother or sister who cares "
        "for the same parent. Social Security Scotland pays only one of them. "
        "The model can't tell whom a carer cares for, so it takes each young "
        "carer to care for a different person unless this says otherwise."
    )
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ssi/2019/324/regulation/7"
