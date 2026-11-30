from policyengine_uk.model_api import *


class BSPContributionCondition(Enum):
    UNKNOWN = "Unknown"
    MET = "Met"
    NOT_MET = "Not met"


class bsp_contribution_condition(Variable):
    value_type = Enum
    possible_values = BSPContributionCondition
    default_value = BSPContributionCondition.UNKNOWN
    entity = Person
    label = "Bereavement Support Payment contribution condition"
    documentation = (
        "Whether the deceased paid Class 1 or Class 2 National Insurance giving "
        "an earnings factor of at least 25 times the lower earnings limit in any "
        "tax year of their working life, or was an employed earner who died from "
        "a qualifying work-related injury or disease."
    )
    definition_period = ETERNITY
    reference = "https://www.legislation.gov.uk/ukpga/2014/19/section/31"
