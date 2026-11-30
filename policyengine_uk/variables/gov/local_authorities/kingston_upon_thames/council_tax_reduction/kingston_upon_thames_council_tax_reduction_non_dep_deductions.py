from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    local_non_dep_deductions,
)


class kingston_upon_thames_council_tax_reduction_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Non-dependant deductions for Kingston upon Thames Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.kingston.gov.uk/sites/default/files/2026-07/Council%20Tax%20Reduction%20Scheme%202026-27.pdf"

    def formula(benunit, period, parameters):
        return local_non_dep_deductions(
            benunit,
            period,
            "kingston_upon_thames_council_tax_reduction_individual_non_dep_deduction",
            one_deduction_for_uc_couples=False,
        )
