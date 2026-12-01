from policyengine_uk.model_api import *


class ScottishCouncilTaxReductionChildPlacement(Enum):
    UNKNOWN = "Placement unknown"
    PARENT_OR_KINSHIP = "Lives with a parent, a person with parental responsibility or an approved kinship carer"
    FOSTER = "Placed with a foster carer"
    OTHER = "Other non-foster placement"


class council_tax_reduction_working_age_scottish_child_placement(Variable):
    value_type = Enum
    possible_values = ScottishCouncilTaxReductionChildPlacement
    default_value = ScottishCouncilTaxReductionChildPlacement.UNKNOWN
    entity = Person
    label = "Child placement for Scottish working-age Council Tax Reduction"
    documentation = (
        "Placement of a child or young person in the applicant's benefit unit. "
        "The model treats membership of that unit as normal residence. "
        "It retains the exclusion for a looked-after child whose placement is unknown."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/7/2022-04-01",
        "https://www.legislation.gov.uk/ssi/2024/230/regulation/3/made",
    )
