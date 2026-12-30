from fractions import Fraction

from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments
from policyengine_uk.utils.single_precision import exact_pence, whole_pence
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    LOANS_BEGAN,
    income_above_guarantee,
    on_pension_credit_route,
)
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest.support_for_mortgage_interest_loan import (
    as_fractions,
    lowest_whole_pence,
    nearest_penny,
    published_decimal,
)


class pension_credit_loan_deduction(Variable):
    label = "Loan share of the Pension Credit non-dependant deduction"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/14",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14",
    )

    def formula(benunit, period, parameters):
        year = period.start.year
        result = np.zeros(benunit.count)
        if year < LOANS_BEGAN:
            return result
        capital = benunit("support_for_mortgage_interest_loan_capital", period)
        costs = benunit("pension_credit_eligible_housing_costs", period)
        both = (capital > 0) & (costs > 0)
        if not both.any():
            return result
        total = benunit("pension_credit_housing_costs_deduction", period)
        both = both & (total > 0)
        if not both.any():
            return result

        # The guarantee includes the very housing addition we are finding.
        # Get the excess over the rest of it once, then add housing back below.
        with benunit.simulation.temporary_branch("pc_before_housing") as branch:
            branch.set_input("housing_costs_minimum_guarantee_addition", period, result)
            families = branch.populations["benunit"]
            rows = np.flatnonzero(both & on_pension_credit_route(families, period))
            if not rows.size:
                return result
            excess = income_above_guarantee(families, period)[rows]
            higher = families(
                "support_for_mortgage_interest_higher_limit_applies", period
            )

        # Regulations 10 and 11. Use the same debt and limits as the loan.
        limits = parameters(period).gov.dwp.support_for_mortgage_interest.capital_limit
        limit = where(higher[rows], limits.higher, limits.lower)
        debt = as_fractions(min_(lowest_whole_pence(capital[rows]), limit * 100))
        weeks = WEEKS_IN_YEAR
        housing = np.ceil(exact_pence(costs[rows]) / weeks) * weeks
        deduction = whole_pence(total[rows])
        housing_pence = as_fractions(housing)
        weekly = as_fractions(deduction) / weeks
        rates = parameters.gov.dwp.support_for_mortgage_interest.standard_interest_rate
        payments = [
            (
                debt * published_decimal(rate.interest),
                Fraction(weight).limit_denominator(366),
            )
            for rate, weight in fiscal_year_segments({"interest": rates}, year)
        ]

        # Reg 14 step 3 applies to the total. Like joint occupier shares, the
        # model rounds the weekly share to the nearest penny, half up. A smaller
        # share can increase excess income and reduce the loan again. Starting
        # at the full deduction gives a decreasing sequence of whole pence.
        share = deduction
        while True:
            addition = max_(0, housing - deduction + share)
            income = as_fractions(max_(0, excess - addition))
            apportioned = 0
            for interest, weight in payments:
                loan = max_(0, interest - income)
                apportioned += weight * (loan / (loan + housing_pence))
            updated = nearest_penny(apportioned * weekly) * weeks
            if np.array_equal(updated, share):
                break
            share = updated
        result[rows] = share / 100
        return result
