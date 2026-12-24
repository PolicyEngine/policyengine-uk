from calendar import isleap

from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.formula_origin import calculated_by
from policyengine_uk.variables.gov.dwp.carers_allowance_earnings import (
    carers_allowance_earnings,
    earnings_components,
)


class carers_allowance_weekly_earnings_above_limit(Variable):
    value_type = float
    entity = Person
    label = "weekly earnings above the Carer's Allowance earnings limit"
    documentation = (
        "How far the person's weekly net earnings exceed the Carer's Allowance "
        "earnings limit, or zero at or below it. The regulation tests the "
        "earnings of the preceding week; pay is spread over 52 weeks "
        "and trading profit over the days of the tax year. The model disregards a fraction of a penny, as regulation 5 "
        "of the Computation of Earnings Regulations requires when that favours "
        "the claimant. Any excess means the person is gainfully employed; "
        "where the Budget 2026 earnings taper applies, the allowance tapers "
        "away on it instead of stopping."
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
            title="Computation of Earnings Regulations 1996 reg. 11",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/11",
        ),
        dict(
            title="Computation of Earnings Regulations 1996 reg. 13",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/13",
        ),
    ]

    def formula(person, period, parameters):
        limit = parameters(period).gov.dwp.carers_allowance.earnings_limit
        # A supplied or replaced annual amount carries no source breakdown.
        name = "carers_allowance_earnings"
        holder = person.get_holder(name)
        supplied = period in holder.get_input_periods(person.simulation.branch_name)
        if (
            not supplied
            and not holder.variable.is_neutralized
            and calculated_by(person, name, period, carers_allowance_earnings)
        ):
            net, trading = earnings_components(person, period, parameters, weekly=True)
            # The February in an April-to-April tax year falls in year + 1.
            days = 365 + isleap(period.start.year + 1)
            weekly = (net - trading) / WEEKS_IN_YEAR + trading * 7 / days
        else:
            weekly = (
                exact_amount(person("carers_allowance_earnings", period))
                / WEEKS_IN_YEAR
            )
        # Remove binary noise and disregard subpennies only after adding.
        weekly_pence = np.floor(np.round(weekly * 100, 6))
        return max_(0, weekly_pence / 100 - limit)
