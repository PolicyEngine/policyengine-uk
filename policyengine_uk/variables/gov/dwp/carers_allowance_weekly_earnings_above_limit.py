from calendar import isleap

from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.dwp.carers_allowance_earnings import (
    carers_allowance_earnings,
    earnings_components,
)


def weekly_earnings_pence(weekly):
    """Discard a fraction once in the total (SI 1996/2745 reg 5, ESA reg 3(a))."""
    # ESA stores the weekly amount as float32. Recover whole pennies that
    # round to that value, retaining the precision of calculated carer pay.
    if weekly.dtype == np.float32:
        weekly = exact_amount(weekly)
    return np.floor(np.round(weekly * 100, 6))


class carers_allowance_weekly_earnings_above_limit(Variable):
    value_type = float
    entity = Person
    label = "weekly earnings above the Carer's Allowance earnings limit"
    documentation = (
        "How far the person's weekly net earnings exceed the Carer's Allowance "
        "earnings limit, or zero at or below it. The regulation tests the "
        "earnings of the preceding week; pay is spread over 52 weeks "
        "and trading profit over the days of the tax year. Regulation 5 of the "
        "Computation of Earnings Regulations disregards a fraction of a penny "
        "when that favours the claimant, and the model does so once, in the "
        "weekly total. An annual net amount that is entered, or that a reform "
        "works out in its own way, has no split between pay and profit, so "
        "all of it is spread over 52 weeks. Any excess means the person is "
        "gainfully employed; where the Budget 2026 earnings taper applies, the "
        "allowance tapers away on it instead of stopping."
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
            title="Computation of Earnings Regulations 1996 reg. 8",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/8",
        ),
        dict(
            title="Computation of Earnings Regulations 1996 reg. 11",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/11",
        ),
        dict(
            title="Computation of Earnings Regulations 1996 reg. 13",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/13",
        ),
        dict(
            title="DWP Decision Makers Guide chapter 15 paras 15013, 15494 and 15533",
            href="https://assets.publishing.service.gov.uk/media/69a04ed307d7bff3604d6dc3/dmgch15.pdf",
        ),
    ]

    def formula(person, period, parameters):
        limit = parameters(period).gov.dwp.carers_allowance.earnings_limit
        # An annual amount that is entered, or that a reform works out in its
        # own way (a formula, defined_for, a sum, or nothing), has no split
        # between pay and profit, so all of it is spread over 52 weeks.
        if replaces_definition(person, carers_allowance_earnings, period):
            annual = person("carers_allowance_earnings", period)
            weekly = exact_amount(annual) / WEEKS_IN_YEAR
        else:
            net, trading = earnings_components(person, period, parameters, weekly=True)
            # Reg. 8(1)(b)(iii) divides a year's pay by 52. Reg. 11(1)(a)
            # averages profit over a year, which is 365 days, or 366 with 29
            # February (DMG 15494 and 15533). An April-to-April tax year has
            # the February of the next calendar year.
            days = 365 + isleap(period.start.year + 1)
            weekly = (net - trading) / WEEKS_IN_YEAR + trading * 7 / days
        # Remove binary noise. Round only the final figure (DMG 15013).
        weekly_pence = weekly_earnings_pence(weekly)
        return max_(0, weekly_pence / 100 - limit)
