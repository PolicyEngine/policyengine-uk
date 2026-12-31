"""Value means-tested capital as the capital-valuation regulations require.

Universal Credit calculates capital "at its current market value or surrender
value less— (a) where there would be expenses attributable to sale, 10%; and
(b) the amount of any encumbrances secured on it" (UC Regs 2013 reg. 49(1),
https://www.legislation.gov.uk/uksi/2013/376/regulation/49).
The legacy means tests have equivalent rules (HB Regs 2006 reg. 47, IS Regs
1987 reg. 49, JSA Regs 1996 reg. 111, ESA Regs 2008 reg. 113, SPC Regs 2002
reg. 19). Each programme sets its own rate and the capital sources whose sale
would incur expenses in a ``capital.sale_expenses`` parameter node, and how it
rounds a fraction of a penny in ``capital.round_down``: to the nearest penny
for Universal Credit and the ordinary Housing Benefit assessment. Income
Support, income-based JSA and income-related ESA use downward rounding at
baseline. Pension Credit compares downward and upward rounding where the
choice can change entitlement.
"""

import numpy as np
from policyengine_core.model_api import max_, min_, where

from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input
from policyengine_uk.variables.gov.dwp._person_capital_pool import (
    SHARE_PARTS,
    counted_person_sources,
    household_capital_sources,
    household_sources,
)
from policyengine_uk.variables.household.wealth.share_like_capital import (
    RELATIVE_TOLERANCE,
    share_like_capital,
)
from policyengine_uk.variables.household.wealth.share_like_capital_with_sale_expenses import (
    COMPONENTS,
    formula_split,
    share_like_capital_with_sale_expenses,
)
from policyengine_uk.variables.household.wealth.share_like_capital_without_sale_expenses import (
    share_like_capital_without_sale_expenses,
)

SHARES_WITH_EXPENSES, SHARES_WITHOUT_EXPENSES = SHARE_PARTS
WHOLE_PENNY_LIMIT = 131_072


# Household inputs holding the debt secured on each capital source, such as a
# mortgage on a second property. The debt is deducted from the source it is
# secured on and that source is floored at nil, so negative equity in one
# source never reduces another (ADM H1615-H1616). Each source is a category
# summed over the household's assets, so within a category the debts on one
# asset still offset equity in another.
SECURED_DEBT = {
    "other_residential_property_value": "other_residential_property_secured_debt",
    "non_residential_property_value": "non_residential_property_secured_debt",
    "owned_land": "owned_land_secured_debt",
}


def _switched_off(simulation, variable, period):
    """Core returns the default before evaluating a neutralised or abolished source."""
    if variable.is_neutralized:
        return True
    try:
        return bool(
            simulation.tax_benefit_system.parameters(period).gov.abolitions[
                variable.name
            ]
        )
    except (AttributeError, KeyError):
        # The baseline has no abolitions node, and a reform may omit this source.
        return False


def uses_baseline_formula(household, period, baseline):
    name = baseline.__name__
    variable = household.simulation.tax_benefit_system.get_variable(name)
    formula = variable.get_formula(period)
    # Core loads variable files under system-specific module names.
    return (
        formula is not None
        and formula.__code__ == baseline.formula.__code__
        and not _switched_off(household.simulation, variable, period)
        and variable.defined_for is None
        and supplied_input(household, name, period) is None
    )


def precise_isa_total(household, period, source, stored):
    """Recover each member's pennies before summing a derived ISA total."""
    balance = f"{source}_balance"
    simulation = household.simulation
    variable = simulation.tax_benefit_system.get_variable(source)
    if (
        variable.adds != [balance]
        or variable.subtracts
        or variable.get_formula(period) is not None
        or _switched_off(simulation, variable, period)
        or variable.defined_for is not None
        or is_supplied_input(household, source, period, stored)
    ):
        return exact_amount(stored)
    # A dataset may project its own earlier total instead of summing members.
    projected = getattr(simulation, "_stored_household_total", None)
    if projected is not None and projected(variable, period) is not None:
        return exact_amount(stored)
    return household.sum(exact_amount(household.members(balance, period)))


def precise_share_split(household, period, parameters):
    """Recover the inputs before splitting and keep a supplied or reformed split."""
    stored = {name: exact_amount(household(name, period)) for name in SHARE_PARTS}
    if not all(
        uses_baseline_formula(household, period, variable)
        for variable in (
            share_like_capital_with_sale_expenses,
            share_like_capital_without_sale_expenses,
        )
    ):
        return stored

    components = {name: household(name, period) for name in COMPONENTS}
    itemised = sum(components.values())
    recovered = {name: exact_amount(amount) for name, amount in components.items()}
    isa = "stocks_and_shares_isa"
    recovered[isa] = precise_isa_total(household, period, isa, components[isa])
    total = exact_amount(household("share_like_capital", period))
    if uses_baseline_formula(household, period, share_like_capital):
        aggregate = household("corporate_wealth", period)
        tolerance = RELATIVE_TOLERANCE * max_(abs(aggregate), itemised)
        # Keep the aggregate selection and the stored total where its
        # components exceed the penny-recovery range.
        inputs_in_range = np.logical_and.reduce(
            [abs(amount) < WHOLE_PENNY_LIMIT for amount in components.values()]
        )
        uses_components = (
            (itemised > 0)
            & (itemised - aggregate > tolerance)
            & ((abs(total) < WHOLE_PENNY_LIMIT) | inputs_in_range)
        )
        total = where(uses_components, sum(recovered.values()), total)
    exempt = parameters(period).gov.dwp.share_like_capital.without_sale_expenses
    listed = sum(
        recovered[name] if name in recovered else exact_amount(household(name, period))
        for name in exempt
    )
    without = where(itemised > 0, min_(max_(0, total), max_(0, listed)), 0)
    baseline = formula_split(household, period, parameters)
    return {
        SHARES_WITH_EXPENSES: where(
            baseline, total - without, stored[SHARES_WITH_EXPENSES]
        ),
        SHARES_WITHOUT_EXPENSES: where(
            baseline, without, stored[SHARES_WITHOUT_EXPENSES]
        ),
    }


def household_capital_amounts(household, period, parameters, capital, leaves_pool=None):
    """Household source amounts after moving personal balances to their holders."""
    law = parameters(period)
    held_in = household_sources(law)
    sources = household_capital_sources(capital)
    parts = (
        precise_share_split(household, period, parameters)
        if any(source in sources for source in SHARE_PARTS)
        else {}
    )
    balances = {}
    for source in counted_person_sources(capital, law):
        if source in held_in:
            held = exact_amount(household.members(source, period))
            if leaves_pool is not None:
                held = where(leaves_pool, held, 0)
            target = held_in[source]
            balances[target] = balances.get(target, 0) + household.sum(held)
    amounts = {}
    for source in sources:
        if source in parts:
            gross = parts[source]
        elif source == "cash_isa":
            gross = precise_isa_total(
                household, period, source, household(source, period)
            )
        else:
            gross = exact_amount(household(source, period))
        amounts[source] = gross
        if source in balances:
            net = gross - balances[source]
            amounts[source] = where(gross >= 0, max_(0, net), net)
    return amounts


def valued_capital(benunit, period, parameters, capital, leaves_pool=None):
    """Value the household pool less attributed balances, sale expenses and debt."""
    household = benunit.household
    group = household.reference_entity
    amounts = household_capital_amounts(group, period, parameters, capital, leaves_pool)
    return household.transform_and_bubble_up(
        valued_household_sources(group, period, capital, amounts)
    )


def valued_household_sources(household, period, capital, amounts, round_up=False):
    """Value supplied gross household source amounts."""
    total = household.empty_array()
    for source, value in amounts.items():
        incurs_expenses = source in capital.sale_expenses.sources
        rate = capital.sale_expenses.rate if incurs_expenses else 0
        if source in SECURED_DEBT:
            value = secured_capital(
                value,
                rate,
                household(SECURED_DEBT[source], period),
                capital.round_down,
                round_up,
            )
        elif incurs_expenses:
            value = round_to_penny(value * (1 - rate), capital.round_down, round_up)
        total = total + value
    return total


def secured_capital(market_value, rate, debt, round_down, round_up=False):
    """Deduct sale expenses and nonnegative secured debt before penny rounding."""
    return round_to_penny(
        max_(0, market_value * (1 - rate) - max_(0, exact_amount(debt))),
        round_down,
        round_up,
    )


def valued_person_capital(
    benunit,
    period,
    parameters,
    capital,
    counted,
    round_up=False,
    *,
    outside_pool_only=False,
):
    """Sum ``capital.person_sources`` over the benefit unit's members for whom
    ``counted`` is true (its claimant and partner), in float64.

    A source whose formula can give a fraction of a penny
    (``CALCULATED_PERSON_SOURCES``) is valued to the penny under the
    programme's rule, like any other valuation. The baseline formula is
    worked again in float64, so float32 cannot move the rounding, and only
    where the variable's ``defined_for`` mask applies it, as Core does. Like
    Core, it runs no formula when the mask applies to nobody.
    Use the stored value for an explicit input or replacement formula, then
    apply the programme's penny rounding. Any other source is a stored
    amount.

    With ``outside_pool_only``, count only sources absent from the household
    pool, so a report draws on that pool only for its remaining value.
    The function counts only the sources ``counted_person_sources`` keeps. A
    person source that a household source includes (``household_sources``,
    under the law at ``period``) holds pounds the formulas moved out of that
    household source, so the function values it as ``valued_capital`` values
    the household source: less the sale-expense rate where
    ``capital.sale_expenses.sources`` lists the household source. A reform
    that takes stocks_and_shares_isa off
    gov.dwp.share_like_capital.without_sale_expenses moves the stocks and
    shares ISAs into share_like_capital_with_sale_expenses, so the function
    then values the balances less the rate too."""
    person = benunit.members
    law = parameters(period)
    held_in = household_sources(law)
    total = 0
    for source in counted_person_sources(capital, law):
        if outside_pool_only and source in held_in:
            continue
        stored = person(source, period)
        value = exact_amount(stored)
        if held_in.get(source) in capital.sale_expenses.sources:
            value = round_to_penny(
                value * counted_share(capital.sale_expenses, held_in[source]),
                capital.round_down,
                round_up,
            )
        if source in CALCULATED_PERSON_SOURCES:
            calculate = CALCULATED_PERSON_SOURCES[source]
            # A holder can predate a reform; the system owns the active formula.
            variable = person.simulation.tax_benefit_system.get_variable(source)
            if (
                not _switched_off(person.simulation, variable, period)
                and variable.get_formula(period) is calculate
                and supplied_input(person, source, period) is None
            ):
                applicable = None
                if variable.defined_for is not None:
                    # Core keeps the formula's result only where the
                    # defined_for variable is above zero and stores the
                    # default elsewhere, and runs no formula when it is
                    # above zero for nobody; do the same.
                    applicable = (
                        person.simulation.calculate(
                            variable.defined_for, period, map_to=variable.entity.key
                        )
                        > 0
                    )
                if applicable is None or applicable.any():
                    exact = calculate(person, period, parameters)
                    if applicable is not None:
                        exact = np.where(applicable, exact, value)
                    value = exact
            value = round_to_penny(value, capital.round_down, round_up)
        total = total + benunit.sum(value * counted)
    return total


def lifetime_isa_surrender_value(person, period, parameters):
    """Surrender value of each person's Lifetime ISAs, in float64: the balance
    less the withdrawal charge below the charge-free age, and the whole balance
    from that age.

    75% of a whole-penny balance can end in a quarter or half penny (75% of
    £0.26 is £0.195), which float32 would store as 0.19499999 and so move a
    nearest-penny rounding; 75% of £1,000.04 is £750.03."""
    p = parameters(period).gov.hmrc.isa.lifetime
    balance = exact_amount(person("lifetime_isa_balance", period))
    charge_free = person("age", period) >= p.charge_free_age
    return np.where(charge_free, balance, balance * (1 - p.withdrawal_charge))


# Person-level capital sources the means tests value from their inputs, each
# mapped to the float64 calculation of its value.
CALCULATED_PERSON_SOURCES = {
    "lifetime_isa_countable_capital": lifetime_isa_surrender_value,
}


def counted_share(sale_expenses, source):
    """Share of a source's market value counted as capital: 90% where its
    sale would incur expenses (reg. 49(1)(a)), otherwise all of it."""
    return 1 - sale_expenses.rate if source in sale_expenses.sources else 1


def less_sale_expenses(value, rate, round_down):
    """Market value less the sale-expense ``rate`` (reg. 49(1)(a)), rounded to
    the penny under the programme's rule.

    The deduction is worked on the exact stored value: 250 shares at £4.1375
    are £1,034.375, and less 10% that is £930.9375, so £930.93 rounded down
    (ADM H1665) or £930.94 to the nearest penny (UC Regs 2013 reg. 6(1))."""
    return round_to_penny(
        exact_amount(value) * (1 - np.asarray(rate, dtype=np.float64)), round_down
    )


def exact_amount(amount):
    """``amount`` in float64, with float32 storage error removed.

    Inputs are stored in float32, which holds £1,000.10 as 1,000.0999756 and
    90% of £16,001 as 14,400.8994. A float32 value, or one widened from
    float32 to float64, is taken to be a whole penny when that penny is within
    half its float32 spacing: it is then the penny the value was stored from.
    Below £131,072 float32 holds every penny, so at most one penny is that
    close. From £131,072 its spacing is wider than a penny, the penny cannot
    be identified, and the value is kept as stored. Beyond the whole-penny
    recovery range, the error can exceed a penny as float32 spacing increases.
    A value in whole pounds below £16,777,216 is stored exactly
    and is unaffected. Any other value (a share price to four decimal places,
    or a float64 that is not a float32) is kept exactly."""
    wide = np.asarray(amount).astype(np.float64)
    pennies = np.round(wide, 2)
    # Zero and subnormal values underflow in np.spacing and in the cast to
    # float32, and an infinite one overflows; neither is a penny that needs
    # recovering.
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        narrow = wide.astype(np.float32)
        precision = np.where(
            narrow == wide,
            np.spacing(np.abs(narrow)).astype(np.float64),
            np.spacing(np.abs(wide)),
        )
        stored_from_penny = (2 * np.abs(pennies - wide) <= precision) & (
            precision < 0.01
        )
    return np.where(stored_from_penny, pennies, wide)


def exact_total(total):
    """A float64 sum of exact amounts, to a millionth of a penny.

    Three whole-penny amounts can add up to 10,000.000000000002 in binary,
    which is not above a limit of £10,000."""
    return np.round(total, 8)


def round_to_penny(amount, round_down, round_up=False):
    """Round to the nearest penny, or to the next lower or higher penny.

    The upward rounding option takes priority over the downward rounding option.

    Universal Credit treats a fraction of half a penny or more as a penny and
    disregards a smaller one (UC Regs 2013 reg. 6(1)), and Housing Benefit may
    do the same (HB Regs 2006 reg. 80). The legacy benefits treat a fraction
    as a penny only where that is to the claimant's advantage (IS Regs 1987
    reg. 27, JSA Regs 1996 reg. 92, ESA Regs 2008 reg. 3(a), SPC Regs 2002
    reg. 24A). Pension Credit compares both directions where rounding can
    change entitlement.

    Computed in float64, and rounded to a millionth of a penny first, so binary
    noise next to a whole or half penny (206.99999999999997 pence for 90% of
    £2.30) does not move it. That tolerance is intended: an amount within a
    millionth of a penny below a whole penny, which only a value that is not
    a whole penny can produce, rounds to that penny."""
    pence = np.round(np.asarray(amount, dtype=np.float64) * 100, 6)
    return (
        where(
            round_up,
            np.ceil(pence),
            where(round_down, np.floor(pence), np.floor(pence + 0.5)),
        )
        / 100
    )
