from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import personal_allowance_amount


def rounded_up(amount, increment):
    """``amount`` rounded up to a multiple of ``increment``. A reform that sets
    the increment to nil (or below) takes the rounding away."""
    if increment <= 0:
        return amount
    return np.ceil(amount / increment) * increment


class marriage_allowance_transferable_amount(Variable):
    value_type = float
    entity = Person
    label = "Marriage Allowance transferable amount"
    documentation = (
        "The fixed amount of personal allowance a Marriage Allowance election "
        "transfers: 10% of the personal allowance in ITA 2007 s. 35(1), "
        "rounded up to a multiple of £10. It does not depend on how much of "
        "the transferor's allowance is unused."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007 s. 55B(4) and (5)",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/55B",
    )
    unit = GBP

    def formula(person, period, parameters):
        gov = parameters(period).gov
        ma = gov.hmrc.income_tax.allowances.marriage_allowance
        amount = personal_allowance_amount(person, period, gov) * ma.max
        share = rounded_up(amount, ma.rounding_increment)
        # 2015-16 is a fixed amount (s. 55B(4)(a)), whatever the allowance.
        return share if ma.fixed_amount == 0 else ma.fixed_amount
