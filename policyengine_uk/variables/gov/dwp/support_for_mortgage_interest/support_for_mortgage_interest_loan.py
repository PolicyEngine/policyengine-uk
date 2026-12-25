from datetime import date

import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import round_to_penny
from policyengine_uk.utils.excise import fiscal_year_segments
from policyengine_uk.utils.single_precision import exact_amount, lower_bound
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    gets_legacy_benefit,
    gets_universal_credit,
    income_above_guarantee,
    on_pension_credit_route,
)


def lowest_whole_pence(stored):
    """The amount in pounds that a stored 32-bit amount stands for.

    Above £131,072 one stored number can stand for two whole numbers of pence.
    This takes the lower, so that insurance equal to the loan on the debt
    entered always covers the loan worked out here.
    """
    lowest = np.ceil(lower_bound(stored) * 100) / 100
    return where(lowest.astype(np.float32) == stored, lowest, exact_amount(stored))


def whole_days(share, year):
    """A stored 32-bit share of the tax year, as the days it stands for."""
    days = (date(year + 1, 4, 6) - date(year, 4, 6)).days
    exact = np.rint(share.astype(np.float64) * days) / days
    return where(exact.astype(np.float32) == share, exact, share)


class support_for_mortgage_interest_loan(Variable):
    value_type = float
    entity = BenUnit
    label = "Support for Mortgage Interest loan"
    documentation = (
        "The loan that the Department for Work and Pensions (in Northern "
        "Ireland, the Department for Communities) offers towards mortgage "
        "interest in the year, if the family takes it up. It is normally paid "
        "to the lender, and the family repays it with interest when the home is "
        "sold or changes hands. It is a debt, so it is not income: no measure "
        "of household income, benefits or government spending counts it. "
        "The loan is the amount owed, up to £200,000 or £100,000, times the "
        "standard interest rate, less income above the Pension Credit minimum "
        "guarantee, deductions for non-dependants (not on Universal Credit) and "
        "mortgage insurance payments (not on Pension Credit), for the part of "
        "the year after the waiting period. Each part of that period takes the "
        "standard interest rate in force then, with income and deductions "
        "spread evenly over the year. The year's loan is rounded once, to the "
        "nearest penny. Nil before 6 April 2018, when help "
        "with mortgage interest was part of the benefits instead: the model "
        "does not include that. "
        "Deductions for non-dependants are Housing Benefit's, and all of them "
        "come off the loan: the law shares them with other housing costs in the "
        "benefit, such as service charges, which the model does not have for "
        "owners. "
        "Not modelled: loans for adaptations for a disabled person, which the "
        "limit leaves out; a family whose income equals the limit for one of the "
        "older benefits, or is above it by less than the loan; and the four "
        "weeks of payments after a return to work."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/2",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/3",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/8",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/10",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/13",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14A",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11",
        "https://www.legislation.gov.uk/ukpga/2016/7/section/18",
    )

    def formula(benunit, period, parameters):
        capital = max_(0, benunit("support_for_mortgage_interest_loan_capital", period))
        if not capital.any():
            return benunit.empty_array()
        # Loans began on 6 April 2018, and the parameters start then.
        year = period.start.year
        if year < 2018:
            return benunit.empty_array()
        p = parameters(period).gov.dwp.support_for_mortgage_interest

        universal_credit = gets_universal_credit(benunit, period)
        legacy = gets_legacy_benefit(benunit, period)
        pension_credit = on_pension_credit_route(benunit, period)
        # Until 2 April 2023 reg. 3(4) refused the offer to a Universal Credit
        # claimant with any earned income, or whose partner had some.
        if not p.universal_credit_allows_earned_income:
            universal_credit = universal_credit & (
                benunit("uc_earned_income_before_work_allowance", period) == 0
            )

        # Reg. 11(1), steps 3 and 4.
        limit = where(
            benunit("support_for_mortgage_interest_higher_limit_applies", period),
            p.capital_limit.higher,
            p.capital_limit.lower,
        )
        covered = min_(lowest_whole_pence(capital), limit)
        # An entitled Universal Credit claimant has no unearned income above
        # their maximum amount, nor a claimant of an older benefit any income
        # above their applicable amount.
        excess_income = where(
            pension_credit, max_(0, income_above_guarantee(benunit, period)), 0
        )
        # Reg. 14 uses the qualifying benefit's own deductions. Those for
        # Pension Credit and ESA have the same weekly amounts as Housing
        # Benefit's, so the model reads Housing Benefit's for all. It has no
        # other housing costs to share them with.
        non_dependants = where(
            legacy | pension_credit,
            exact_amount(benunit("housing_benefit_non_dep_deductions", period)),
            0,
        )

        # Reg. 8(1): the loan starts after the qualifying period.
        served = max_(
            0,
            exact_amount(
                benunit("support_for_mortgage_interest_months_on_benefit", period)
            ),
        )
        qualifying_period = select(
            [universal_credit, legacy],
            [
                p.qualifying_period.universal_credit,
                p.qualifying_period.legacy_benefits * MONTHS_IN_YEAR / WEEKS_IN_YEAR,
            ],
            default=0,
        )
        wait = max_(0, qualifying_period - served) / MONTHS_IN_YEAR
        # Income-related ESA ends part-way through 2026-27 for most claimants,
        # and the loan ends with it unless Universal Credit follows.
        person = benunit.members
        on_esa_alone = (
            legacy
            & (benunit("income_support", period) == 0)
            & (benunit("claimant_or_partner_jsa_income", period) == 0)
        )
        payable_until = where(
            on_esa_alone,
            whole_days(
                benunit.max(
                    person("esa_income_payable_share", period)
                    * person("is_claimant_or_partner", period)
                ),
                year,
            ),
            1,
        )

        # Reg. 13: each payment uses the standard rate in force at the time, so
        # a rate counts only for the part of the year when it was in force and
        # the loan was payable.
        payable = 0
        start = 0
        for rates, share in fiscal_year_segments(
            {
                "standard_interest_rate": parameters.gov.dwp.support_for_mortgage_interest.standard_interest_rate
            },
            year,
        ):
            end = start + share
            payable_share = max_(0, min_(end, payable_until) - max_(start, wait))
            interest = covered * rates.standard_interest_rate
            payable += payable_share * max_(
                0, interest - excess_income - non_dependants
            )
            start = end

        # Reg. 14A.
        insurance = where(
            pension_credit,
            0,
            max_(
                0,
                exact_amount(
                    benunit("support_for_mortgage_interest_insurance_payments", period)
                ),
            ),
        )
        entitled = universal_credit | legacy | pension_credit
        # Every amount above is in 64 bits, and this is the only rounding.
        return entitled * round_to_penny(max_(0, payable - insurance), False)
