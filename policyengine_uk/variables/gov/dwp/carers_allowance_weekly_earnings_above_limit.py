import math
from fractions import Fraction

from policyengine_uk.model_api import *
from policyengine_uk.utils.pence import stored_pence


class carers_allowance_weekly_earnings_above_limit(Variable):
    value_type = float
    entity = Person
    label = "weekly earnings above the Carer's Allowance earnings limit"
    documentation = (
        "How far the person's weekly net earnings exceed the Carer's Allowance "
        "earnings limit, in whole pence for a limit in whole pence, or zero at "
        "or below it. The formula spreads annual earnings evenly over 52 weeks "
        "to stand for the earnings of the preceding week (ICA Regulations reg. "
        "8(1)), for an employed earner's yearly pay (reg. 8(1)(b)(iii)) and a "
        "self-employed earner's average weekly earnings over a year (reg. "
        "11(1)(a)). It disregards a fraction of a penny, as regulation 5 of "
        "the Computation of Earnings Regulations requires when that favours "
        "the claimant. The formula recovers whole pence from single-precision "
        "annual net earnings below £131,072. Any excess means the person is "
        "gainfully employed. It bars entitlement where the earnings cliff "
        "edge applies and reduces the award where the Budget 2026 earnings "
        "taper applies."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Social Security (Invalid Care Allowance) Regulations 1976 reg. 8(1)",
            href="https://www.legislation.gov.uk/uksi/1976/409/regulation/8",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 5",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/5",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 8(1)(b)(iii)",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/8",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 11(1)(a)",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/11",
        ),
    ]

    def formula(person, period, parameters):
        limit = parameters(period).gov.dwp.carers_allowance.earnings_limit
        earnings = person("carers_allowance_earnings", period)
        # carers_allowance_earnings is whole pence, which float32 holds to
        # within half a step (£10,608.52 as 10,608.51953125); stored_pence
        # recovers them exactly below £131,072 a year. An amount entered
        # directly with a fraction of a penny has the fraction disregarded
        # (reg. 5).
        annual_pence = np.floor(stored_pence(earnings))
        # Spread over 52 weeks (regs. 8(1)(b)(iii) and 11(1)(a)), disregarding
        # the fraction of a penny that leaves (reg. 5).
        weekly_pence = np.floor(annual_pence / WEEKS_IN_YEAR)
        if not math.isfinite(limit * 100):
            return max_(0, weekly_pence / 100 - limit)

        # Start from the decimal limit. Subtract its ceiling first so a
        # genuine excess at the next whole penny survives cancellation.
        limit_pence = Fraction(str(limit)) * 100
        ceiling_pence = math.ceil(limit_pence)
        fraction = float(ceiling_pence - limit_pence)
        excess_pence = (weekly_pence - float(ceiling_pence)) + fraction
        return max_(0, excess_pence) / 100
