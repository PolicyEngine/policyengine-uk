from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, whole_pence
from policyengine_uk.variables.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.additional.pension_credit_housing_costs_deduction import (
    joint_debt,
    owner_deductions,
)
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    income_above_guarantee,
    on_pension_credit_route,
)
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest.support_for_mortgage_interest_loan import (
    as_fractions,
    lowest_whole_pence,
    nearest_penny,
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
        if not joint_debt(benunit, period, parameters).any():
            return benunit.empty_array()
        periods = deduction_shares(benunit, period, parameters)
        return sum(weight * share for weight, _, share, _ in periods)


def deduction_shares(benunit, period, parameters):
    """Weight, total and loan deductions in pounds, and excess income in pence."""
    periods = owner_deductions(benunit, period, parameters)
    result = np.zeros(benunit.count)
    capital = joint_debt(benunit, period, parameters)
    costs = benunit("pension_credit_eligible_housing_costs", period)
    if periods[0][0] is None:
        return [(1, periods[0][2], result, result)]
    if capital.any():
        # The guarantee includes the very housing addition we are finding.
        # Get the excess over the rest of it once, then add housing back below.
        with benunit.simulation.temporary_branch("pc_before_housing") as branch:
            branch.set_input("housing_costs_minimum_guarantee_addition", period, result)
            families = branch.populations["benunit"]
            owners = (capital > 0) & on_pension_credit_route(families, period)
            rows = np.flatnonzero(owners & (costs > 0))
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
        housing_pence = as_fractions(housing)
        payments = []
        for rate, weight, total in periods:
            loan_share = where(owners, total, 0)
            income = np.zeros(benunit.count)
            if rows.size:
                share, excess_pence = payment_share(
                    whole_pence(total[rows]), housing_pence, debt * rate, excess
                )
                loan_share[rows] = share / 100
                income[rows] = excess_pence
            payments.append((weight, total, loan_share, income))
        return payments


def payment_share(deduction, housing, interest, excess):
    weeks = WEEKS_IN_YEAR
    weekly = as_fractions(deduction) / weeks

    # Reg 14 step 3 applies to each payment. A smaller share can increase
    # excess income and reduce the loan again. Starting at the full
    # deduction gives a decreasing sequence of whole weekly pence.
    share = deduction
    while True:
        addition = max_(0, housing - deduction + share)
        income = as_fractions(max_(0, excess - addition))
        loan = max_(0, interest - income)
        updated = nearest_penny(weekly * loan / (loan + housing)) * weeks
        if np.array_equal(updated, share):
            return share, income
        share = updated
