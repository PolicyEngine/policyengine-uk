from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    local_non_dep_deductions,
)


class oxford_council_tax_reduction_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Non-dependant deductions for Oxford Council Tax Reduction"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27"

    def formula(benunit, period, parameters):
        return local_non_dep_deductions(
            benunit,
            period,
            "oxford_council_tax_reduction_individual_non_dep_deduction",
        )
