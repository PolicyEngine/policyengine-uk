from policyengine_uk.model_api import *


def annual_standard_allowance(standard_allowance, claimant_type):
    """Twelve monthly amounts, less a temporary increase in the months that
    did not have it.

    ``standard_allowance`` is the parameter node. Its amounts are those in
    force at the start of the tax year."""
    increase = standard_allowance.temporary_increase
    months_without = MONTHS_IN_YEAR - increase.months
    return (
        standard_allowance.amount[claimant_type] * MONTHS_IN_YEAR
        - increase.amount * months_without
    )


class uc_standard_allowance(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit standard allowance"
    documentation = (
        "The standard allowance for a year of monthly assessment periods. In "
        "2021-22 the £86.67 a month coronavirus increase covers the six "
        "periods ending before 6 October 2021."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/36",
        "https://www.legislation.gov.uk/uksi/2021/313/regulation/2/made",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.standard_allowance
        claimant_type = benunit("uc_standard_allowance_claimant_type", period)
        return annual_standard_allowance(p, claimant_type)
