from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    local_non_dep_deductions,
)


class westminster_council_tax_reduction_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "Westminster CTR non-dependent deductions"
    documentation = (
        "Westminster's Cabinet reports describe a scheme based on the "
        "original Default Scheme with specified changes. The model infers "
        "the Universal Credit couple exception from Default Scheme para. "
        "30(3). Westminster's published summary describes non-dependants "
        "and lists rates and exemptions. The operative local couple clause "
        "remains unchecked."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.westminster.gov.uk/sites/default/files/media/documents/council-tax-support-scheme-for-2026-27.pdf",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/30/made",
        "https://committees.westminster.gov.uk/mgAi.aspx?ID=22982",
    )

    def formula(benunit, period, parameters):
        return local_non_dep_deductions(
            benunit,
            period,
            "westminster_council_tax_reduction_individual_non_dep_deduction",
            one_deduction_for_uc_couples=False,
        )
