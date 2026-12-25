from policyengine_uk.model_api import *


class HealthyStartMotherLocation(Enum):
    UNKNOWN = "Not entered"
    IN_BENEFIT_UNIT = "In the child's benefit unit"
    ELSEWHERE = "Not in the child's benefit unit"


class healthy_start_mother_location(Variable):
    label = "Whether the child's mother is in their benefit unit, for Healthy Start"
    documentation = (
        "Enter this for a child under one whose mother is not where the model "
        "presumes. Healthy Start pays one weekly amount for the child and "
        "another for the child's mother, each on its own conditions. If "
        "nothing is entered (UNKNOWN), the model presumes that the mother is "
        "in the benefit unit when a qualifying benefit covers the child, and "
        "is not when none does, as for a foster child with an unrelated "
        "carer. Enter IN_BENEFIT_UNIT for a child that no benefit covers but "
        "whose mother is in the benefit unit, such as a looked-after child "
        "placed with a mother on Income Support. Universal Credit does cover a "
        "looked-after child who lives with a parent, so leave "
        "is_looked_after_by_local_authority off there instead. Enter ELSEWHERE "
        "for a child whose mother is not in the benefit unit, such as the "
        "child of a lone father. Parental "
        "responsibility needs no input: the mother of a child gets the second "
        "amount if she has it, and the child gets that amount instead if she "
        "does not (regulation 3(5))."
    )
    value_type = Enum
    possible_values = HealthyStartMotherLocation
    default_value = HealthyStartMotherLocation.UNKNOWN
    entity = Person
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/478/regulation/4",
    )
