from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_suspension import suspended_months, suspension_award


class num_uc_award_months(Variable):
    value_type = int
    entity = BenUnit
    label = "Months with a Universal Credit award"
    definition_period = YEAR
    documentation = (
        "During the partial floor suspension, count positive monthly awards "
        "before the annual cap and deductions for families receiving Universal "
        "Credit. An entered annual payment counts throughout the year."
    )
    reference = "https://www.legislation.gov.uk/uksi/2021/807/regulation/2"

    def formula(benunit, period, parameters):
        payment = benunit("universal_credit", period)
        if not 0 < suspended_months(
            parameters, period
        ) < MONTHS_IN_YEAR or is_supplied_input(
            benunit, "universal_credit", period, payment
        ):
            return MONTHS_IN_YEAR * (payment > 0)
        _, months = suspension_award(benunit, period, parameters)
        return where(payment > 0, months, 0)
