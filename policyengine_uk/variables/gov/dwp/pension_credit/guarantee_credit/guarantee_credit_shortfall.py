from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_income import (
    income_and_margin,
)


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
        "it. The model stores amounts as 32-bit numbers. The formula reads the "
        "stored guarantee and sources of income, takes each as the whole number "
        "of pence that it stands for, if there is one, and adds and subtracts "
        "in 64 bits. An income equal to the guarantee then leaves exactly nil "
        "and one a fraction of a penny below it leaves about that fraction, "
        "which regulation 24A resolves to the claimant's advantage. Income "
        "after income tax, Class 1 National Insurance or another amount that is "
        "not in whole pence is known only to about a tenth of a penny a year, "
        "and counts as equal to a guarantee that close to it. An income that a "
        "caller enters, or a reform replaces, is used as stored: one that isn't "
        "in whole pence keeps the rounding of its 32-bit number."
    )

    def formula(benunit, period, parameters):
        guarantee = exact_pence(benunit("minimum_guarantee", period))
        income, margin = income_and_margin(benunit, period, parameters, guarantee)
        shortfall = guarantee - income
        return where(np.abs(shortfall) <= margin, 0, shortfall) / 100
