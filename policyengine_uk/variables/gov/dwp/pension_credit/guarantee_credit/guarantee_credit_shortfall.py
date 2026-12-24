from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_income import (
    UNSETTLED_PENCE,
    assessed_income,
    pension_credit_income,
)

# 64-bit sums of a few amounts in pence stay well within this of the true sum.
ARITHMETIC_PENCE = 1e-6


class guarantee_credit_shortfall(Variable):
    label = "Amount by which income falls short of the minimum guarantee"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/2",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/24A",
    )
    documentation = (
        "The minimum guarantee less income for Pension Credit: negative where "
        "income is higher. Guarantee Credit and its income condition both read "
        "it. The formula subtracts before it stores either amount as a 32-bit "
        "number, so an income equal to the guarantee leaves exactly nil and one "
        "a fraction of a penny below it leaves that fraction, which regulation "
        "24A resolves to the claimant's advantage. Income after income tax, "
        "Class 1 National Insurance or another amount that is not in whole "
        "pence is known only to about a tenth of a penny a year, and counts as "
        "equal to a guarantee that close to it. An income that a caller enters, "
        "or a reform replaces, is used as it is."
    )

    def formula(benunit, period, parameters):
        guarantee = exact_pence(benunit("minimum_guarantee", period))
        if replaces_definition(benunit, pension_credit_income, period):
            income = exact_pence(benunit("pension_credit_income", period))
            margin = ARITHMETIC_PENCE
        else:
            income, known = assessed_income(benunit, period, parameters)
            known = known & (guarantee == np.rint(guarantee))
            margin = where(known, ARITHMETIC_PENCE, UNSETTLED_PENCE)
        shortfall = guarantee - income
        return where(np.abs(shortfall) <= margin, 0, shortfall) / 100
