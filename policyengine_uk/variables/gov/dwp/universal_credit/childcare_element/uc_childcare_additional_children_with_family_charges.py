from policyengine_uk.model_api import *


class uc_childcare_additional_children_with_family_charges(Variable):
    value_type = int
    default_value = -1
    entity = BenUnit
    label = "Additional eligible children covered by family childcare charges"
    definition_period = YEAR
    documentation = (
        "Number of eligible children with relevant charges on a claimant "
        "or partner's row and no charges on their own row. Enter zero if "
        "family charges concern only children already counted on their own "
        "rows. Leave this unset when the allocation is unknown."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/38",
    )

    def formula(benunit, period, parameters):
        return benunit.filled_array(-1, dtype=int)
