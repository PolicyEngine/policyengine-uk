from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    local_non_dep_deductions,
)


class newham_council_tax_reduction_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Non-dependant deductions for Newham Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026"

    def formula(benunit, period, parameters):
        return local_non_dep_deductions(
            benunit,
            period,
            "newham_council_tax_reduction_individual_non_dep_deduction",
        )
