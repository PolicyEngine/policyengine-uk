from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    SHARES_WITH_EXPENSES,
    SHARES_WITHOUT_EXPENSES,
    counted_share,
    exact_amount,
    household_capital_amounts,
    round_to_penny,
    uses_baseline_formula,
)
from policyengine_uk.variables.household.wealth.share_like_capital_with_sale_expenses import (
    COMPONENTS,
)

# Unitemised company shares belong to the part with sale expenses.
HOLDINGS_SOURCE = SHARES_WITH_EXPENSES


def company_shares_are_exempt(household, period, parameters):
    """Identify households in which the exempt part holds directly held shares."""
    exempt = parameters(period).gov.dwp.share_like_capital.without_sale_expenses
    if "directly_held_shares" not in exempt:
        return np.zeros(household.count, dtype=bool)
    return (household("directly_held_shares", period) > 0) & (
        add(household, period, COMPONENTS) > 0
    )


def counted_company_holding_share(capital, exempt):
    return where(
        exempt,
        counted_share(capital.sale_expenses, SHARES_WITHOUT_EXPENSES),
        counted_share(capital.sale_expenses, HOLDINGS_SOURCE),
    )


def reported_company_holders(person, period):
    return person("is_uc_claimant", period) & (
        (person.benunit("benunit_reported_capital", period) >= 0)
        | (person.benunit("uc_reported_capital", period) >= 0)
    )


def company_holding_pool(household, period, parameters):
    """Return each bounded gross holding, the shared scale and its valuation rate."""
    person = household.members
    capital = parameters(period).gov.dwp.universal_credit.means_test.capital
    exempt = company_shares_are_exempt(household, period, parameters)
    amounts = household_capital_amounts(
        household,
        period,
        parameters,
        capital,
        ~reported_company_holders(person, period),
    )
    direct_shares = exact_amount(household("directly_held_shares", period))
    budget = max_(
        0,
        where(
            exempt,
            min_(direct_shares, amounts.get(SHARES_WITHOUT_EXPENSES, 0)),
            amounts.get(HOLDINGS_SOURCE, 0),
        ),
    )
    upper_bound = household.project(budget)
    holding = exact_amount(person("uc_company_holding_disregard", period))
    finite = where(np.isfinite(holding), holding, where(holding > 0, upper_bound, 0))
    bounded = min_(upper_bound, max_(0, finite))
    total = household.sum(bounded)
    counted = where(
        exempt,
        SHARES_WITHOUT_EXPENSES in capital.sources,
        HOLDINGS_SOURCE in capital.sources,
    )
    scale = where(
        counted,
        where(total > 0, min_(1, budget / where(total > 0, total, 1)), 1),
        0,
    )
    return bounded, scale, counted_company_holding_share(capital, exempt)


def valued_company_holding_deductions(household, period, parameters, capital):
    """Return the financial reports and uncovered holdings drawn from the pool."""
    person = household.members
    bounded, scale, share = company_holding_pool(household, period, parameters)
    if not uses_baseline_formula(
        household, period, household_uc_company_holding_pool_scale
    ):
        scale = min_(
            scale, max_(0, household("household_uc_company_holding_pool_scale", period))
        )

    reported = reported_company_holders(person, period)
    valued_total = round_to_penny(
        household.sum(bounded) * scale * share, capital.round_down
    )
    valued_covered = round_to_penny(
        household.sum(where(reported, bounded, 0)) * scale * share,
        capital.round_down,
    )

    financial_report = exact_amount(person.benunit("benunit_reported_capital", period))
    complete_override = exact_amount(person.benunit("uc_reported_capital", period))
    own_holdings = person.benunit.sum(
        bounded * person("is_uc_claimant", period)
    ) * household.project(scale)
    # Only the part of a report above its own holdings can spend other capital.
    consumed_other_capital = where(
        complete_override >= 0,
        max_(
            0,
            complete_override
            - round_to_penny(
                own_holdings * household.project(share), capital.round_down
            ),
        ),
        max_(0, financial_report - own_holdings),
    )
    consumed_reports = valued_covered + household.sum(
        consumed_other_capital * person("is_benunit_head", period)
    )
    return consumed_reports, max_(0, valued_total - valued_covered)


class household_uc_company_holding_pool_scale(Variable):
    value_type = float
    entity = Household
    label = "Share of company holdings represented in the UC household financial pool"
    documentation = (
        "Proportional scale for disregarded company holdings drawn from the "
        "household financial pool. The formula bounds each holding by the "
        "nonnegative share source that contains it, then caps their total "
        "against that same source. It treats holders equally and excludes "
        "shares from the pool when Universal Credit's source list excludes "
        "their part. The owner's own regulation 77 substitution is separate."
    )
    definition_period = YEAR
    unit = "/1"

    def formula(household, period, parameters):
        _, scale, _ = company_holding_pool(household, period, parameters)
        return scale
