from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest._qualifying_benefit import (
    LOANS_BEGAN,
)
from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest.support_for_mortgage_interest_loan import (
    lowest_whole_pence,
    published_decimal,
)
from policyengine_uk.variables.gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.additional._housing_costs_non_dependants import (
    NonDependants,
    claimant_exempts_everyone,
    deduction_for_each_person,
    works_part_of_the_year,
)


class pension_credit_housing_costs_deduction(Variable):
    label = "Pension Credit non-dependant deduction before sharing with a loan"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    # Preserve the precision of the sum until it comes off the costs.
    dtype = np.float64
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14"

    def formula(benunit, period, parameters):
        periods = owner_deductions(benunit, period, parameters)
        return sum(weight * total for _, weight, total in periods)


def joint_debt(benunit, period, parameters):
    """Only homes with paragraph 13 costs use the Pension Credit split.

    Where another adult works for part of the year, one deduction for the whole
    year would be too low for the loan as well. Such a home keeps the loan's own
    deduction beside that of the costs."""
    costs = benunit("pension_credit_eligible_housing_costs", period) > 0
    if period.start.year < LOANS_BEGAN or not costs.any():
        return benunit.empty_array()
    capital = max_(0, benunit("support_for_mortgage_interest_loan_capital", period))
    limits = parameters(
        period
    ).gov.dwp.pension_credit.guarantee_credit.non_dependant_deduction
    part_year = works_part_of_the_year(benunit, period, limits, costs | (capital > 0))
    home = benunit.members.household
    split = home.any(benunit.project(costs)) & ~home.any(part_year)
    return where(benunit.any(split), capital, 0)


def owner_deductions(benunit, period, parameters):
    """Annual deductions by rate, before splitting each owner's total."""
    costs = max_(0, benunit("pension_credit_eligible_housing_costs", period))
    zero = [(None, 1, benunit.empty_array())]
    if costs.any():
        capital = joint_debt(benunit, period, parameters)
        occupiers = (costs > 0) | (capital > 0)
        limits = parameters(
            period
        ).gov.dwp.pension_credit.guarantee_credit.non_dependant_deduction
        non_dependants = NonDependants(benunit, period, occupiers, limits)
        if not non_dependants.any.any():
            return zero
        # Other families' awards can read the addition. Hold it at zero
        # while identifying the people who bring a deduction.
        with benunit.simulation.temporary_branch("pc_non_dependants") as branch:
            branch.set_input(
                "housing_costs_minimum_guarantee_addition",
                period,
                np.zeros(benunit.count),
            )
            families = branch.populations["benunit"]
            amounts = deduction_for_each_person(
                benunit,
                families,
                period,
                limits,
                occupiers,
            )
            if capital.any():
                higher = families(
                    "support_for_mortgage_interest_higher_limit_applies", period
                )
        exempt = claimant_exempts_everyone(benunit, period)
        housing = exact_pence(costs)
        if not capital.any():
            total = non_dependants.deductions(amounts, housing)
            return [(None, 1, where(exempt, 0, total))]

        # Para 14(5). Use interest before excess income because the owners'
        # guarantees themselves include the additions being calculated.
        p = parameters(period).gov.dwp.support_for_mortgage_interest.capital_limit
        debt = min_(lowest_whole_pence(capital), where(higher, p.higher, p.lower) * 100)
        rates = parameters.gov.dwp.support_for_mortgage_interest.standard_interest_rate
        periods = []
        for rate, weight in fiscal_year_segments(
            {"interest": rates}, period.start.year
        ):
            fraction = published_decimal(rate.interest)
            # Scale both terms to keep whole pence exact at half-penny ties.
            basis = housing * fraction.denominator + debt * fraction.numerator
            total = non_dependants.deductions(amounts, basis)
            periods.append((fraction, weight, where(exempt, 0, total)))
        return periods
    return zero
