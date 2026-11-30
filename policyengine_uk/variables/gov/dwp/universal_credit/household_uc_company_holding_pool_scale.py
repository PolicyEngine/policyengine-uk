from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    SHARES_WITH_EXPENSES,
    SHARES_WITHOUT_EXPENSES,
    counted_share,
    exact_amount,
    household_capital_amounts,
    precise_share_split,
    round_to_penny,
    uses_baseline_formula,
)
from policyengine_uk.variables.household.wealth.share_like_capital_with_sale_expenses import (
    COMPONENTS,
)

HOLDINGS_SOURCE = SHARES_WITH_EXPENSES


def reported_company_holders(person, period):
    return person("is_uc_claimant", period) & (
        (person.benunit("benunit_reported_capital", period) >= 0)
        | (person.benunit("uc_reported_capital", period) >= 0)
    )


def company_holding_backing(household, period, parameters, amounts):
    """Find the gross share balances available to back company holdings."""
    exempt = parameters(period).gov.dwp.share_like_capital.without_sale_expenses
    directly_held_shares_are_exempt = "directly_held_shares" in exempt
    other_sale_sources = [
        source
        for source in COMPONENTS
        if source != "directly_held_shares" and source not in exempt
    ]
    if not directly_held_shares_are_exempt and not other_sale_sources:
        return (
            max_(0, amounts.get(SHARES_WITH_EXPENSES, household.empty_array())),
            0,
            household.filled_array(False),
        )

    itemised = add(household, period, COMPONENTS) > 0
    shares = exact_amount(household("directly_held_shares", period))
    reclassified = directly_held_shares_are_exempt & itemised & (shares > 0)
    parts = precise_share_split(household, period, parameters)
    with_expenses = max_(
        0, amounts.get(SHARES_WITH_EXPENSES, parts[SHARES_WITH_EXPENSES])
    )
    without_expenses = amounts.get(
        SHARES_WITHOUT_EXPENSES, parts[SHARES_WITHOUT_EXPENSES]
    )
    non_exempt_funds = sum(
        max_(0, exact_amount(household(source, period)))
        for source in other_sale_sources
    )
    with_company_backing = min_(
        with_expenses, max_(0, parts[SHARES_WITH_EXPENSES] - non_exempt_funds)
    )
    return (
        where(itemised, with_company_backing, with_expenses),
        where(reclassified, max_(0, min_(shares, without_expenses)), 0),
        reclassified,
    )


def company_holding_pool(household, period, parameters, capital, amounts):
    """Allocate one gross holding budget across the two share sources."""
    with_backing, without_backing, reclassified = company_holding_backing(
        household, period, parameters, amounts
    )
    person = household.members
    upper_bound = household.project(with_backing + without_backing)
    holdings = exact_amount(person("uc_company_holding_disregard", period))
    finite = where(np.isfinite(holdings), holdings, where(holdings > 0, upper_bound, 0))
    bounded = min_(upper_bound, max_(0, finite))
    total = household.sum(bounded)
    divisor = where(total > 0, total, 1)
    # Unitemised shares support the company holding before any itemised shares
    # that a reform moves to the other part. Each holder shares both budgets
    # in proportion to their bounded holding.
    with_draw = min_(total, with_backing)
    without_draw = min_(max_(0, total - with_draw), without_backing)
    fractions = {
        SHARES_WITH_EXPENSES: with_draw / divisor,
        SHARES_WITHOUT_EXPENSES: without_draw / divisor,
    }
    default_source_counted = where(
        reclassified & (with_backing == 0),
        SHARES_WITHOUT_EXPENSES in capital.sources,
        SHARES_WITH_EXPENSES in capital.sources,
    )
    scale = where(
        total > 0,
        sum(fractions[source] for source in fractions if source in amounts),
        default_source_counted,
    )
    return holdings, bounded, fractions, scale, reclassified & (with_backing == 0)


def valued_company_holding_deductions(
    household, period, parameters, capital, amounts=None
):
    """Return report and uncovered pool deductions and the owner's own valuation."""
    person = household.members
    reported = reported_company_holders(person, period)
    if amounts is None:
        amounts = household_capital_amounts(
            household, period, parameters, capital, ~reported
        )
    holdings, bounded, fractions, scale, only_exempt = company_holding_pool(
        household, period, parameters, capital, amounts
    )
    pool_fraction = 1
    if not uses_baseline_formula(
        household, period, household_uc_company_holding_pool_scale
    ):
        override = max_(0, household("household_uc_company_holding_pool_scale", period))
        pool_fraction = min_(1, override / where(scale > 0, scale, 1))

    claimant_holdings = person.benunit.sum(
        where(person("is_uc_claimant", period), bounded, 0)
    )
    raw_claimant_holdings = person.benunit.sum(
        where(person("is_uc_claimant", period), holdings, 0)
    )
    fallback_rate = household.project(
        where(
            only_exempt,
            counted_share(capital.sale_expenses, SHARES_WITHOUT_EXPENSES),
            counted_share(capital.sale_expenses, SHARES_WITH_EXPENSES),
        )
    )
    own_value = raw_claimant_holdings * fallback_rate
    pool_own_gross = 0
    pool_own_value = 0
    covered_deduction = 0
    total_deduction = 0
    total_holdings = household.sum(bounded)
    covered_holdings = household.sum(where(reported, bounded, 0))
    for source, fraction in fractions.items():
        rate = counted_share(capital.sale_expenses, source)
        own_gross = claimant_holdings * household.project(fraction)
        own_value = own_value + own_gross * (rate - fallback_rate)
        if source in amounts:
            fraction = fraction * pool_fraction
            pooled_gross = claimant_holdings * household.project(fraction)
            pool_own_gross = pool_own_gross + pooled_gross
            pool_own_value = pool_own_value + pooled_gross * rate
            gross = amounts[source]
            remaining = gross - total_holdings * fraction
            after_reports = gross - covered_holdings * fraction
            if source in capital.sale_expenses.sources:
                gross = round_to_penny(gross * rate, capital.round_down)
                remaining = round_to_penny(remaining * rate, capital.round_down)
                after_reports = round_to_penny(after_reports * rate, capital.round_down)
            covered_deduction = covered_deduction + gross - after_reports
            total_deduction = total_deduction + gross - remaining

    # A report can draw from other capital only above its own backed holdings.
    financial_report = exact_amount(person.benunit("benunit_reported_capital", period))
    complete_override = exact_amount(person.benunit("uc_reported_capital", period))
    consumed_other_capital = where(
        complete_override >= 0,
        max_(0, complete_override - round_to_penny(pool_own_value, capital.round_down)),
        max_(0, financial_report - pool_own_gross),
    )
    consumed_reports = covered_deduction + household.sum(
        consumed_other_capital * person("is_benunit_head", period)
    )
    return (
        consumed_reports,
        max_(0, total_deduction - covered_deduction),
        round_to_penny(own_value, capital.round_down),
    )


class household_uc_company_holding_pool_scale(Variable):
    value_type = float
    entity = Household
    label = "Share of company holdings represented in the UC household financial pool"
    documentation = (
        "Proportional scale for disregarded company holdings drawn from the "
        "household financial pool. The formula bounds each holding by the "
        "available share sources and caps the combined draw against those "
        "sources. It apportions each source across holders and counts the "
        "part backed by sources on Universal Credit's list."
    )
    definition_period = YEAR
    unit = "/1"

    def formula(household, period, parameters):
        capital = parameters(period).gov.dwp.universal_credit.means_test.capital
        amounts = household_capital_amounts(
            household,
            period,
            parameters,
            capital,
            ~reported_company_holders(household.members, period),
        )
        _, _, _, scale, _ = company_holding_pool(
            household, period, parameters, capital, amounts
        )
        return scale
