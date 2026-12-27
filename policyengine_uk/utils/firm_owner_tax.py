"""Income tax and National Insurance on one owner's share of an
unincorporated firm's profit, as if it were the owner's only income.

This is an illustrative firm-side figure. The household side, where the
owner's self_employment_income bears income tax, Class 2 and Class 4 through
the person formulas, is the source of truth; these functions repeat only
the band arithmetic and read only gov.hmrc parameters. Left out: other
income, the trading allowance, losses brought forward, the Class 4 annual
maximum, Gift Aid, Marriage Allowance, the High Income Child Benefit Charge
and student loans.
"""

import numpy as np

from policyengine_uk.utils.class_2 import class_2_contribution_weeks, class_2_liable


def owner_personal_allowance(profit, hmrc):
    """The personal allowance, tapered on adjusted net income above the
    limit, with the profit as the owner's only income (ITA 2007 s. 35)."""
    pa = hmrc.income_tax.allowances.personal_allowance
    excess = np.maximum(profit - pa.maximum_ANI, 0)
    return np.maximum(np.ceil(pa.amount - excess * pa.reduction_rate), 0)


def owner_income_tax(profit, in_scotland, hmrc):
    """Income tax on the profit less the personal allowance, at the UK rates
    or, for an owner in Scotland, the Scottish rates."""
    rates = hmrc.income_tax.rates
    taxable = np.maximum(profit - owner_personal_allowance(profit, hmrc), 0)
    return np.where(
        in_scotland,
        rates.scotland.rates.calc(taxable),
        rates.uk.calc(taxable),
    )


def owner_class_4_ni(profit, hmrc):
    """Class 4 contributions on the profit, with no annual maximum."""
    return hmrc.national_insurance.class_4.contribution_scale.calc(profit)


def owner_class_2_ni(profit, hmrc, year: int):
    """Class 2 contributions for a full year of self-employment on the
    profit. The flat rate is nil from 2024-25."""
    class_2 = hmrc.national_insurance.class_2
    weeks = class_2_contribution_weeks(year)
    return class_2_liable(profit, class_2) * class_2.flat_rate * weeks
