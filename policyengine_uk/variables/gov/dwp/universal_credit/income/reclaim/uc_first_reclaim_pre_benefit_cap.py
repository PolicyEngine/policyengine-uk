from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.income.reclaim._amounts import (
    is_reclaim_month,
    pence,
    tapered,
)


class uc_first_reclaim_pre_benefit_cap(Variable):
    value_type = float
    unit = GBP
    entity = BenUnit
    definition_period = MONTH
    defined_for = "uc_first_reclaim_supported"
    label = "First consecutive Universal Credit reclaim before benefit cap"
    documentation = (
        "Check uc_first_reclaim_supported before reading this amount. "
        "It covers one assessment period before benefit cap and deductions, "
        "separate from the annual Universal Credit estimate. Read one month "
        "at a time: a year's sum is not an award."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/2012/5/section/8",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/6/2022-07-01",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22/2022-07-01",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/54A/2022-07-01",
    )

    def formula(benunit, period, parameters):
        if not is_reclaim_month(period):
            return benunit.empty_array()
        maximum = pence(benunit("uc_reclaim_maximum_amount", period))
        earnings = pence(benunit("uc_reclaim_earnings", period))
        surplus = pence(benunit("uc_first_reclaim_surplus", period))
        allowance = pence(benunit("uc_reclaim_work_allowance", period))
        rate = parameters(period).gov.dwp.universal_credit.means_test.reduction_rate
        reduction = tapered(max_(earnings + surplus - allowance, 0), rate)
        return max_(maximum - reduction, 0) / 100
