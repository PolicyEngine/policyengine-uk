from policyengine_uk.model_api import *


class best_start_responsible_for_child(Variable):
    label = "Family responsible for the child for Best Start Grant"
    documentation = (
        "Assumes responsibility for children in the benefit unit unless "
        "looked after by a local authority. An adoption, an approved kinship "
        "placement or a separate determination of responsibility counts "
        "even for a looked-after child."
    )
    value_type = bool
    entity = Person
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2018/370/regulation/9",
        "https://www.legislation.gov.uk/ssi/2018/370/regulation/10",
    )

    def formula(person, period, parameters):
        placement = person("scottish_council_tax_reduction_child_placement", period)
        return (
            ~person("is_looked_after_child", period)
            | (placement == placement.possible_values.APPROVED_KINSHIP_CARER)
            | person("is_placed_for_adoption", period)
            | person("child_limit_adoption_exception", period)
            | person("best_start_responsible_for_looked_after_child", period)
        )
