from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    periods_in_payment,
)


class num_uc_award_months(Variable):
    value_type = int
    entity = BenUnit
    label = "Months with a Universal Credit award"
    definition_period = YEAR
    documentation = (
        "For families receiving Universal Credit, count positive monthly awards "
        "before the annual cap and deductions during the partial floor "
        "suspension, and where a disabled child's addition covers some months. "
        "Any other award, and an entered annual payment, counts throughout the "
        "year."
    )
    reference = "https://www.legislation.gov.uk/uksi/2021/807/regulation/2"

    def formula(benunit, period, parameters):
        return periods_in_payment(benunit, period, parameters).sum(axis=0)
