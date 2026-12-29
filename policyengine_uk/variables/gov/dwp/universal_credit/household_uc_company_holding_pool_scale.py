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
    valued_person_capital,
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
            np.fmax(0, amounts.get(SHARES_WITH_EXPENSES, household.empty_array())),
            0,
            household.filled_array(False),
        )

    itemised = add(household, period, COMPONENTS) > 0
    shares = exact_amount(household("directly_held_shares", period))
    reclassified = directly_held_shares_are_exempt & itemised & (shares > 0)
    parts = precise_share_split(household, period, parameters)
    with_part = parts[SHARES_WITH_EXPENSES]
    with_expenses = max_(0, amounts.get(SHARES_WITH_EXPENSES, with_part))
    without_expenses = amounts.get(
        SHARES_WITHOUT_EXPENSES, parts[SHARES_WITHOUT_EXPENSES]
    )
    # Reserve the signed amount the other components add to the split.
    non_exempt_funds = sum(
        exact_amount(household(source, period)) for source in other_sale_sources
    )
    with_company_backing = min_(with_expenses, max_(0, with_part - non_exempt_funds))
    with_backing = where(itemised, with_company_backing, with_expenses)
    without_backing = where(reclassified, max_(0, min_(shares, without_expenses)), 0)
    # A known omitted balance can identify which source holds a company
    # holding. Missing balances cannot back holdings, even if counted.
    return np.fmax(0, with_backing), np.fmax(0, without_backing), reclassified


def company_holding_pool(household, period, parameters, amounts):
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
        SHARES_WITHOUT_EXPENSES in amounts,
        SHARES_WITH_EXPENSES in amounts,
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
        household, period, parameters, amounts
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
    own_value_without_counted_backing = raw_claimant_holdings * fallback_rate
    own_value_from_counted_shares = 0
    pool_own_gross = 0
    pool_own_value = 0
    covered_deduction = 0
    total_deduction = 0
    total_holdings = household.sum(bounded)
    covered_holdings = household.sum(where(reported, bounded, 0))
    covered_share = claimant_holdings / household.project(
        where(covered_holdings > 0, covered_holdings, 1)
    )
    for source, fraction in fractions.items():
        rate = counted_share(capital.sale_expenses, source)
        own_gross = claimant_holdings * household.project(fraction)
        own_value_without_counted_backing -= own_gross * fallback_rate
        if source not in amounts:
            own_value_without_counted_backing += own_gross * rate
            continue

        # A missing proxy has no holding deduction. Keep the original
        # amount, including NaN, in the unreported household assessment.
        gross = np.fmax(0, amounts[source])
        # The owner's override cannot include other units' known holdings.
        # Value the change from adding only this unit's holding back to
        # the shares left after all known holdings have been removed.
        own_remaining = household.project(gross - total_holdings * fraction)
        own_before = own_remaining + own_gross

        fraction = fraction * pool_fraction
        pool_own_gross += claimant_holdings * household.project(fraction)
        remaining = gross - total_holdings * fraction
        after_reports = gross - covered_holdings * fraction
        if source in capital.sale_expenses.sources:
            gross = round_to_penny(gross * rate, capital.round_down)
            own_before = round_to_penny(own_before * rate, capital.round_down)
            own_remaining = round_to_penny(own_remaining * rate, capital.round_down)
            remaining = round_to_penny(remaining * rate, capital.round_down)
            after_reports = round_to_penny(after_reports * rate, capital.round_down)

        # A complete override already includes the valued source.
        own_value_from_counted_shares += where(
            own_gross > 0, own_before - own_remaining, 0
        )
        # Reports share the change in the rounded pool valuation in
        # proportion to their backed holdings.
        source_covered_deduction = gross - after_reports
        pool_own_value += household.project(source_covered_deduction) * covered_share
        covered_deduction += source_covered_deduction
        total_deduction += gross - remaining

    # The report includes capital that the pool doesn't hold, such as a Lifetime
    # ISA. Only the remainder can draw on the pool beyond the backed holdings.
    # The unit's own ISAs in the pool leave it whatever the report says.
    own_capital = valued_person_capital(
        person.benunit, period, parameters, capital, reported
    )
    outside_pool = valued_person_capital(
        person.benunit, period, parameters, capital, reported, outside_pool_only=True
    )
    in_pool = max_(0, own_capital - outside_pool)
    outside_pool = max_(0, outside_pool)
    financial_report = exact_amount(person.benunit("benunit_reported_capital", period))
    complete_override = exact_amount(person.benunit("uc_reported_capital", period))
    consumed_other_capital = where(
        complete_override >= 0,
        max_(in_pool, complete_override - outside_pool - pool_own_value),
        max_(in_pool, financial_report - outside_pool - pool_own_gross),
    )
    consumed_reports = covered_deduction + household.sum(
        consumed_other_capital * person("is_benunit_head", period)
    )
    return (
        consumed_reports,
        max_(0, total_deduction - covered_deduction),
        own_value_from_counted_shares
        + round_to_penny(own_value_without_counted_backing, capital.round_down),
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
        _, _, _, scale, _ = company_holding_pool(household, period, parameters, amounts)
        return scale
