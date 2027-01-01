"""Share-like capital in the means tests, itemised and valued by asset type.

The capital lists name share_like_capital's two parts:
share_like_capital_with_sale_expenses (directly held shares, and all of an
unitemised corporate_wealth), which the sale-expense lists value less 10%, and
share_like_capital_without_sale_expenses (unit and investment trusts, stocks
and shares ISAs), valued in full.

Invariants:
1. share_like_capital is corporate_wealth as supplied (any sign, any fraction)
   unless the itemised components exceed it beyond the rounding tolerance, in
   which case it is their sum.
2. Where the itemised holdings sum to nil or less, the part with sale
   expenses is all of share_like_capital and the other part is exactly nil;
   otherwise the part with sale expenses is share_like_capital less trusts
   and ISAs, held between nil and share_like_capital. Whatever the signs of
   the holdings, the two parts add up to share_like_capital within half its
   float32 spacing.
3. Differential: for identical unitemised inputs, every programme's assessable
   capital and UC eligibility equal those under the lists before itemising
   (corporate_wealth valued less 10%), exactly, annually and monthly.
4. Split effect: a consistent split raises a working-age single adult's UC
   capital by 10% of trusts plus ISAs, against the unitemised lists.
5. The UC capital pool excludes disregarded company holdings (reg. 77(2))
   before valuing the remaining shares. Unitemised shares back the holding
   first. A reform that reclassifies directly held shares bounds the draw
   on the other part by those itemised shares. Only counted sources
   contribute to the pool deduction. The owner deducts the gross holding
   from a financial report and the source-valued holding from a complete
   override.
6. The exempt list exists from the first date any capital list does.
7. Valuation by type: given only itemised holdings, with the ISAs held as the
   person's own balances, the six DWP means tests count savings, cash ISAs,
   unit trusts and stocks and shares ISAs in full and directly held shares
   less 10%. Each result must equal the float32 representation of the integer-pence expectation.
8. A reform that removes stocks_and_shares_isa from the exempt list moves a
   member's stocks and shares ISA balance with the household's ISAs into the
   part with sale expenses: the formulas net the balance out of that part
   and count it in the holder's unit less 10%.
9. A person's stocks and shares ISA balance holds no more than the holdings
   behind the part that holds the ISAs (the listed holdings, held between
   nil and share_like_capital, while the list names the ISAs; the rest of
   share_like_capital for the part with sale expenses once it does not),
   allowing for the one float32 rounding that forms them, and all of a
   balance those holdings cover, for any list of two holdings. Universal
   Credit counts each part on its lists within rounding of the holdings
   behind it.
10. Where none of stocks_and_shares_isa, share_like_capital and the
   holdings behind the part that holds the ISAs is missing (NaN), the
   balances hold no more than that stored part, or nil where it is nil or
   less, except that where both stored parts equal the split the parts' own
   formulas give, they may hold up to share_like_capital's float32 spacing
   more. With all three present, where a direct input, or a replaced or
   neutralised formula of either part, makes either stored part differ from
   that split, the stored part bounds the balances however little it falls
   short of the holdings behind it, so the pool never counts less than nil
   of a stored part of nil or more. A missing (NaN) stored part that holds
   the ISAs never replaces those holdings as a bound on the balances. A
   missing stocks_and_shares_isa or share_like_capital makes the overall
   bound missing, so finite balances of nil or more pass through unchanged.
   Matching stored splits preserve the ISA backing bound. Assessable capital
   can differ when a supplied or replaced split uses the stored amounts.
"""

from fractions import Fraction

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.model_api import Household, Reform, Variable
from policyengine_uk.variables.gov.dwp.universal_credit.uc_assessable_capital import (
    uc_assessable_capital,
)
from policyengine_uk.variables.gov.dwp.universal_credit.uc_reported_capital import (
    uc_reported_capital,
)
from policyengine_uk.variables.household.wealth.share_like_capital import (
    RELATIVE_TOLERANCE,
)
from policyengine_uk.variables.household.wealth.share_like_capital_with_sale_expenses import (
    formula_split,
)

COMPONENTS = (
    "directly_held_shares",
    "unit_and_investment_trusts",
    "stocks_and_shares_isa",
)
WITH, WITHOUT = (
    "share_like_capital_with_sale_expenses",
    "share_like_capital_without_sale_expenses",
)
LEGAL_RATE = 0.1
NODES = {
    "uc_assessable_capital": "gov.dwp.universal_credit.means_test.capital",
    "housing_benefit_assessable_capital": "gov.dwp.housing_benefit.means_test.capital",
    "income_support_assessable_capital": "gov.dwp.income_support.means_test.capital",
    "jsa_income_assessable_capital": "gov.dwp.JSA.income.capital",
    "esa_income_assessable_capital": "gov.dwp.ESA.income.capital",
    "pension_credit_assessable_capital": "gov.dwp.pension_credit.income.capital",
}
YEAR = 2026
SETTINGS = settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)

system = CountryTaxBenefitSystem()


def _node(path):
    node = system.parameters
    for part in path.split("."):
        node = getattr(node, part)
    return node


def _parameter(path):
    return _node(path)(f"{YEAR}-01-01")


def _unitemised(sources):
    """The list before itemising: corporate_wealth where the share parts are."""
    out = []
    for source in sources:
        if source == WITHOUT:
            continue
        out.append("corporate_wealth" if source == WITH else source)
    return out


# For the projected year too: a bare year would leave the next on current law.
# The year after both is on current law again.
UNITEMISED_REFORM = {
    f"{node}.{name}": {
        f"{YEAR}-01-01.{YEAR + 1}-12-31": _unitemised(_parameter(f"{node}.{name}"))
    }
    for node in NODES.values()
    for name in ("sources", "sale_expenses.sources")
}

# Pounds and pence, as a dataset stores them in float64; the engine rounds
# each to float32, which is the rounding the tolerance has to absorb.
money = st.integers(min_value=0, max_value=20_000_000).map(lambda pence: pence / 100)
signed_money = st.integers(min_value=-500_000, max_value=20_000_000).map(
    lambda pence: pence / 100
)


def _situation(households, age=None):
    people, benunits, hhs = {}, {}, {}
    for i, assets in enumerate(households):
        people[f"p{i}"] = {"age": {YEAR: age or (70 if i % 2 else 30)}}
        benunits[f"b{i}"] = {"members": [f"p{i}"], "would_claim_uc": {YEAR: True}}
        hhs[f"h{i}"] = {
            "members": [f"p{i}"],
            **{name: {YEAR: float(value)} for name, value in assets.items()},
        }
    return {"people": people, "benunits": benunits, "households": hhs}


def _results(households, reform=None, period=YEAR, age=None):
    return _read(
        Simulation(situation=_situation(households, age), reform=reform), period
    )


def _fresh(simulation):
    """A copy with only what building ``simulation`` stored or calculated.

    That holds while nothing is calculated in ``simulation`` itself. The copy
    stands in for building it again, which with a reform rebuilds every
    parameter.
    """
    return simulation.clone(clone_tax_benefit_system=False)


def _read(sim, period=YEAR):
    out = {v: sim.calculate(v, period) for v in NODES}
    out["is_uc_eligible"] = sim.calculate("is_uc_eligible", period)
    for v in ("share_like_capital", WITH, WITHOUT):
        out[v] = sim.calculate(v, YEAR)
    return out


@pytest.mark.parametrize("variable", NODES)
def test_lists_name_the_two_parts(variable):
    sources = list(_parameter(f"{NODES[variable]}.sources"))
    sale = list(_parameter(f"{NODES[variable]}.sale_expenses.sources"))
    assert WITH in sources and WITHOUT in sources
    assert not {"corporate_wealth", "share_like_capital", *COMPONENTS} & set(sources)
    assert WITH in sale and WITHOUT not in sale
    assert not {"corporate_wealth", *COMPONENTS} & set(sale)
    # Deposit balances have no costs of sale (ADM H1607, H1675).
    assert "cash_isa" in sources and not {"savings", "cash_isa"} & set(sale)
    without = set(_parameter("gov.dwp.share_like_capital.without_sale_expenses"))
    assert without == {"unit_and_investment_trusts", "stocks_and_shares_isa"}


@SETTINGS
@given(
    st.lists(
        st.tuples(
            signed_money,
            st.tuples(signed_money, signed_money, signed_money),
            st.booleans(),
        ),
        min_size=1,
        max_size=40,
    )
)
# Subtracting trusts and ISA one at a time leaves £0.015625 here; grouped, nil.
@example([(399_999.984375, (0.0, 200_000.0, 199_999.984375), True)])
# Trusts and ISA exceed corporate_wealth by float32 rounding: floored at nil.
@example([(16_000.0, (0.0, 8_000.01, 8_000.0), True)])
# Shares of £1 billion, trusts of -£1 billion and a £1 ISA itemise £1, and
# trusts and ISA come to -£1 billion in float32. Floored at nil alone, the
# part with sale expenses would hold £1 billion and the other -£1 billion,
# which add up to nil; capped at the £1 total, it holds £1 and the other nil.
@example([(0.0, (1_000_000_000.0, -1_000_000_000.0, 1.0), True)])
def test_share_like_capital_and_its_parts(rows):
    households = []
    for corporate_wealth, components, itemise in rows:
        assets = {"corporate_wealth": corporate_wealth}
        if itemise:
            assets |= dict(zip(COMPONENTS, components))
        households.append(assets)
    got = _results(households)
    for i, assets in enumerate(households):
        cw = np.float32(assets["corporate_wealth"])
        values = [np.float32(assets.get(c, 0)) for c in COMPONENTS]
        # The engine's float32 grouping: components added left to right, the
        # exempt holdings summed before they are subtracted.
        itemised = np.float32(np.float32(values[0] + values[1]) + values[2])
        exempt = np.float32(values[1] + values[2])
        tolerance = RELATIVE_TOLERANCE * max(abs(cw), itemised)
        share_like = got["share_like_capital"][i]
        if itemised > 0 and itemised - cw > tolerance:
            assert share_like == itemised
        else:
            assert share_like == cw
        if itemised <= 0:
            assert got[WITH][i] == share_like and got[WITHOUT][i] == 0
        else:
            assert got[WITH][i] == min(
                share_like, max(np.float32(0), np.float32(share_like - exempt))
            )
            assert got[WITHOUT][i] == np.float32(share_like - got[WITH][i])
        # The parts add up to the total within half its float32 spacing:
        # the part without sale expenses rounds once, and it is no larger
        # than the total.
        gap = (
            Fraction(float(got[WITH][i]))
            + Fraction(float(got[WITHOUT][i]))
            - Fraction(float(share_like))
        )
        assert abs(gap) <= Fraction(float(np.spacing(np.abs(share_like)))) / 2


def test_float32_grouping_of_the_exempt_holdings():
    """Trusts and ISA summed first: corporate_wealth of £399,999.984375 and
    £200,000 + £199,999.984375 of exempt holdings both round to £400,000 in
    float32, so the part with sale expenses is nil; subtracting the two one at
    a time would leave £0.015625."""
    households = [
        {
            "corporate_wealth": 399_999.984375,
            "unit_and_investment_trusts": 200_000,
            "stocks_and_shares_isa": 199_999.984375,
        }
    ]
    got = _results(households)
    assert got[WITH][0] == 0


def test_exempt_holdings_above_the_aggregate_by_rounding_leave_nil_with_expenses():
    """£8,000.01 of trusts and an £8,000 ISA add up in float32 to
    £16,000.009765625, above £16,000 of corporate_wealth by less than a
    millionth, so share_like_capital keeps the £16,000. Subtracting the exempt
    holdings would leave -£0.009765625; the part with sale expenses stops at
    nil, and the part without holds all £16,000."""
    households = [
        {
            "corporate_wealth": 16_000,
            "unit_and_investment_trusts": 8_000.01,
            "stocks_and_shares_isa": 8_000,
        }
    ]
    got = _results(households)
    assert got["share_like_capital"][0] == 16_000
    assert got[WITH][0] == 0 and got[WITHOUT][0] == 16_000


def test_an_empty_exempt_list_values_everything_less_10_percent():
    """A ruling that every share-like holding takes the 10% is a parameter edit."""
    reform = {"gov.dwp.share_like_capital.without_sale_expenses": {str(YEAR): []}}
    households = [
        {"savings": 1_000, "corporate_wealth": 12_000},
        {
            "savings": 1_000,
            "directly_held_shares": 4_000,
            "unit_and_investment_trusts": 3_000,
            "stocks_and_shares_isa": 5_000,
        },
    ]
    got = _results(households, reform=reform, age=30)
    assert list(got[WITH]) == [12_000, 12_000]
    assert list(got[WITHOUT]) == [0, 0]
    # £1,000 + 90% of £12,000 either way.
    assert got["uc_assessable_capital"] == pytest.approx([11_800, 11_800])


# The ISAs take the deduction; unit and investment trusts keep full value.
ISAS_WITH_SALE_EXPENSES = {
    "gov.dwp.share_like_capital.without_sale_expenses": {
        str(YEAR): ["unit_and_investment_trusts"]
    }
}
WORKING_AGE = [name for name in NODES if name != "pension_credit_assessable_capital"]


def _isa_holders():
    """A sole working-age holder of a £5,000 stocks and shares ISA; a tenant
    and a lodger in separate benefit units sharing £1,000 of savings, the
    lodger holding a £5,000 ISA; and a sole pension-age holder of a £5,000
    ISA. The ISAs are person balances, with no household total stored, and
    no unit claims a passporting benefit."""
    people = {
        "holder": {"age": {YEAR: 30}},
        "tenant": {"age": {YEAR: 30}},
        "lodger": {"age": {YEAR: 30}},
        "pensioner": {"age": {YEAR: 70}},
    }
    for name in ("holder", "lodger", "pensioner"):
        people[name]["stocks_and_shares_isa_balance"] = {YEAR: 5_000}
    no_claims = {
        "would_claim_uc": {YEAR: False},
        "would_claim_IS": {YEAR: False},
        "would_claim_pc": {YEAR: False},
    }
    return {
        "people": people,
        "benunits": {
            f"{name}_unit": {"members": [name], **no_claims} for name in people
        },
        "households": {
            "alone": {"members": ["holder"]},
            "shared": {"members": ["tenant", "lodger"], "savings": {YEAR: 1_000}},
            "retired": {"members": ["pensioner"]},
        },
    }


def test_a_reform_that_takes_isas_out_of_the_exempt_list_values_person_isas_less_10_percent():
    """Each household's share_like_capital is its £5,000 of ISAs, the sum of
    the balances. At baseline the part without sale expenses holds it, and
    the holder counts the balance in full: £5,000 alone, and in the shared
    household £500 of the savings each and the lodger's £5,000, so
    [£500, £5,500].

    Without stocks_and_shares_isa on the exempt list, the part with sale
    expenses holds the £5,000 and the balance leaves that part, so the pool
    keeps nil of it. The holder counts 90% of the £5,000, £4,500. In the
    shared household the pool keeps the £1,000 of savings, £500 for each
    unit, and the lodger adds £4,500: [£500, £5,000]. Netting the balance
    out of the empty part without sale expenses instead would give the sole
    holder £5,000 (a pool of £4,500 less £5,000, floored at nil, plus the
    balance in full) and the shared household [£250, £5,250] (a pool of
    £1,000 + £4,500 - £5,000 = £500, then the balance in full).
    """
    baseline = Simulation(situation=_isa_holders())
    reformed = Simulation(situation=_isa_holders(), reform=ISAS_WITH_SALE_EXPENSES)
    assert list(baseline.calculate(WITHOUT, YEAR)) == [5_000, 5_000, 5_000]
    assert list(reformed.calculate(WITH, YEAR)) == [5_000, 5_000, 5_000]
    assert list(reformed.calculate(WITHOUT, YEAR)) == [0, 0, 0]
    for simulation in (baseline, reformed):
        assert list(
            simulation.calculate("stocks_and_shares_isa_countable_capital", YEAR)
        ) == [5_000, 0, 5_000, 5_000]
    # Units: holder, tenant, lodger, pensioner.
    for name in WORKING_AGE:
        assert list(baseline.calculate(name, YEAR)[:3]) == [5_000, 500, 5_500], name
        assert list(reformed.calculate(name, YEAR)[:3]) == [4_500, 500, 5_000], name
    pension_credit = "pension_credit_assessable_capital"
    assert baseline.calculate(pension_credit, YEAR)[3] == 5_000
    assert reformed.calculate(pension_credit, YEAR)[3] == 4_500


def test_a_balance_its_listed_holdings_cover_keeps_its_whole_value():
    """A sole holder's £100.01 ISA balance inside £20,000.01 of
    corporate_wealth: the part with sale expenses is £19,900.00 in float32,
    and the part without it, the difference, 100.009765625, a quarter of a
    thousandth short of the 100.01000214 balance. That is rounding: the
    listed holdings behind the part, the £100.01 ISA, cover the balance, so
    the holder keeps the whole balance, as before the part bounded it: UC counts
    90% of £19,900, £17,910, plus the part less the balance, plus the
    balance, £18,010.01.

    Trusts of -£5,000 beside £6,000 of shares and a lodger's £5,000 ISA
    leave share_like_capital at £6,000, all in the part with sale expenses,
    and nil in the part that would hold the ISA: trusts and ISA sum to nil.
    The balance can't take
    £5,000 out of nil, so the lodger holds nil, and the pool counts 90% of
    £6,000, £5,400, shared by two units: [£2,700, £2,700]. Netting £5,000 out
    of the empty part would give [£200, £5,200]."""
    situation = {
        "people": {
            "holder": {
                "age": {YEAR: 30},
                "stocks_and_shares_isa_balance": {YEAR: 100.01},
            },
            "tenant": {"age": {YEAR: 30}},
            "lodger": {
                "age": {YEAR: 30},
                "stocks_and_shares_isa_balance": {YEAR: 5_000},
            },
        },
        "benunits": {
            f"{name}_unit": {"members": [name]}
            for name in ("holder", "tenant", "lodger")
        },
        "households": {
            "rounding": {
                "members": ["holder"],
                "corporate_wealth": {YEAR: 20_000.01},
            },
            "signed": {
                "members": ["tenant", "lodger"],
                "directly_held_shares": {YEAR: 6_000},
                "unit_and_investment_trusts": {YEAR: -5_000},
            },
        },
    }
    sim = Simulation(situation=situation)
    assert list(sim.calculate(WITH, YEAR)) == [19_900, 6_000]
    assert list(sim.calculate(WITHOUT, YEAR)) == [np.float32(100.009765625), 0]
    held = sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)
    assert list(held) == [np.float32(100.01), 0, 0]
    uc = sim.calculate("uc_assessable_capital", YEAR)
    assert list(uc) == [np.float32(18_010.01), 2_700, 2_700]


UC_NODE = NODES["uc_assessable_capital"]


def _uc_lists_without(part):
    """A reform that drops ``part`` from UC's capital and sale-expense lists."""
    return {
        f"{UC_NODE}.{name}": {
            str(YEAR): [
                source for source in _parameter(f"{UC_NODE}.{name}") if source != part
            ]
        }
        for name in ("sources", "sale_expenses.sources")
    }


def _sole_isa_holders(rows):
    """One working-age adult per household and benefit unit, with
    corporate_wealth, directly held shares and unit trusts on the household
    and a stocks and shares ISA balance on the person, no household ISA total
    stored, so stocks_and_shares_isa is the balance."""
    people, benunits, homes = {}, {}, {}
    for i, (corporate_wealth, shares, trusts, balance) in enumerate(rows):
        people[f"p{i}"] = {
            "age": {YEAR: 30},
            "stocks_and_shares_isa_balance": {YEAR: float(balance)},
        }
        benunits[f"b{i}"] = {"members": [f"p{i}"]}
        homes[f"h{i}"] = {
            "members": [f"p{i}"],
            "corporate_wealth": {YEAR: float(corporate_wealth)},
            "directly_held_shares": {YEAR: float(shares)},
            "unit_and_investment_trusts": {YEAR: float(trusts)},
        }
    return {"people": people, "benunits": benunits, "households": homes}


def test_a_balance_counts_nothing_the_holdings_behind_its_part_do_not_hold():
    """Review r2's witness and two like it, where the holdings behind the
    part that holds the ISAs come to nil although share_like_capital's
    float32 spacing is at least the £1 balance.

    1. Shares of £8,388,608 (2**23), trusts of -£1 and a £1 ISA balance:
       the itemised sum is £8,388,608, so share_like_capital is £8,388,608.
       Trusts and ISA sum to exactly nil, so the part with sale expenses is
       £8,388,608, the part without nil, and the balance holds nil. With the
       part with sale expenses off UC's lists, UC counts nothing; bounded by
       the smaller of the ISA total and share_like_capital, the £1 would be
       netted from the empty part, floored at nil, and counted: £1.
    2. corporate_wealth of £16,777,216 (2**24), shares of -£2 and a £1 ISA
       balance: the itemised sum is -£1, so share_like_capital is the
       £16,777,216, all of it in the part with sale expenses, and the
       balance holds nil. With that part off UC's lists, UC counts nothing.
    3. With stocks_and_shares_isa off the exempt list, shares of -£1, trusts
       of £8,388,608 and a £1 ISA balance: share_like_capital is £8,388,608,
       all of it trusts, so the part with sale expenses, which now holds the
       ISAs, is nil, and the balance holds nil. With the part without sale
       expenses off UC's lists, UC counts nothing, not 90% of £1.

    UC at baseline is 90% of share_like_capital in cases 1 and 2,
    £7,549,747.20 and £15,099,494.40, which float32 holds as £7,549,747 and
    £15,099,494, and in case 3 under the exempt-list reform alone the
    £8,388,608 of trusts in full."""
    rows = [(0, 2**23, -1, 1), (2**24, -2, 0, 1)]
    baseline = Simulation(situation=_sole_isa_holders(rows))
    reformed = Simulation(
        situation=_sole_isa_holders(rows), reform=_uc_lists_without(WITH)
    )
    for sim in (baseline, reformed):
        assert list(sim.calculate("share_like_capital", YEAR)) == [2**23, 2**24]
        assert list(sim.calculate(WITH, YEAR)) == [2**23, 2**24]
        assert list(sim.calculate(WITHOUT, YEAR)) == [0, 0]
        held = sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)
        assert list(held) == [0, 0]
    assert list(baseline.calculate("uc_assessable_capital", YEAR)) == [
        np.float32(7_549_747.2),
        np.float32(15_099_494.4),
    ]
    assert list(reformed.calculate("uc_assessable_capital", YEAR)) == [0, 0]

    mirror = _sole_isa_holders([(0, -1, 2**23, 1)])
    exempt_list = ISAS_WITH_SALE_EXPENSES
    for reform, uc in (
        (exempt_list, 2**23),
        ({**exempt_list, **_uc_lists_without(WITHOUT)}, 0),
    ):
        sim = Simulation(situation=mirror, reform=reform)
        assert sim.calculate(WITH, YEAR)[0] == 0
        assert sim.calculate(WITHOUT, YEAR)[0] == 2**23
        assert sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)[0] == 0
        assert sim.calculate("uc_assessable_capital", YEAR)[0] == uc


def _exact(value):
    return Fraction(float(value))


# Signed holdings at and beside powers of two, where share_like_capital's
# float32 spacing is a hundredth of a penny (2**10), £1 (2**23), £2 (2**24)
# and £4 (2**25), and balances of a few pounds up to the power itself.
SWEEP = [
    (corporate_wealth, shares, trusts, balance)
    for power in (2.0, 2.0**10, 2.0**23, 2.0**24, 2.0**25)
    for corporate_wealth in (0, power)
    for shares in (0, power, power - 1, -1, -2, -power)
    for trusts in (0, power, power - 1, -1, -2, -power)
    for balance in (1, 2, 3, power)
]


EXEMPT_NODE = "gov.dwp.share_like_capital.without_sale_expenses"
# The baseline list, and two reforms that take the ISAs off it: the trusts
# alone, and the shares with the trusts, whose float32 sum rounds before the
# part with sale expenses subtracts it.
SWEEP_LISTS = {
    "baseline": None,
    "trusts": ["unit_and_investment_trusts"],
    "shares_and_trusts": ["directly_held_shares", "unit_and_investment_trusts"],
}


@pytest.mark.parametrize("exempt_list", list(SWEEP_LISTS))
def test_isa_balances_stay_within_the_holdings_behind_their_part(exempt_list):
    """Invariant 9, swept over SWEEP with each exempt list in SWEEP_LISTS,
    and UC counting both parts, only the part without sale expenses, and
    only the part with them.

    Worked in exact arithmetic from the float32 holdings: the holdings behind
    the part that holds the ISAs are, where the itemised sum is positive, the
    listed holdings' sum held between nil and share_like_capital, or for the
    part with sale expenses share_like_capital less that; otherwise nil, or
    all of share_like_capital. The engine forms them with one rounding: the
    float32 listed sum, or share_like_capital less the listed holdings in
    float64, which holds these whole-pound amounts exactly, rounded to
    float32 where it bounds the balance. Then:
    - the balance holds between nil and the smaller of itself and
      share_like_capital, and within that rounding of the smaller of those
      and the holdings, so it holds all of a balance the holdings cover;
    - each part lies within share_like_capital's float32 spacing plus the
      listed sum's rounding of the holdings behind it;
    - UC counts each part on its lists at its value there, within the parts'
      and the balance's rounding, a penny for each valuation, and float32's
      step at the result.
    """
    names = SWEEP_LISTS[exempt_list] or _parameter(EXEMPT_NODE)
    isas_exempt = "stocks_and_shares_isa" in names
    exempt = {} if exempt_list == "baseline" else {EXEMPT_NODE: {str(YEAR): names}}
    situation = _sole_isa_holders(SWEEP)
    holder_part = WITHOUT if isas_exempt else WITH
    for counted in ((WITH, WITHOUT), (WITHOUT,), (WITH,)):
        dropped = {WITH, WITHOUT} - set(counted)
        reform = dict(exempt)
        for part in dropped:
            reform |= _uc_lists_without(part)
        sim = Simulation(situation=situation, reform=reform or None)
        share_like = sim.calculate("share_like_capital", YEAR)
        isa_total = sim.calculate("stocks_and_shares_isa", YEAR)
        parts = {name: sim.calculate(name, YEAR) for name in (WITH, WITHOUT)}
        held = sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)
        uc = sim.calculate("uc_assessable_capital", YEAR)
        for i, (_, shares, trusts, balance) in enumerate(SWEEP):
            row = (SWEEP[i], exempt_list, counted)
            values = dict(
                zip(
                    (
                        "directly_held_shares",
                        "unit_and_investment_trusts",
                        "stocks_and_shares_isa",
                    ),
                    (np.float32(v) for v in (shares, trusts, balance)),
                )
            )
            shares, trusts, balance = values.values()
            itemised = np.float32(np.float32(shares + trusts) + balance)
            listed = [values[name] for name in names]
            listed_sum = sum(_exact(v) for v in listed)
            # The engine adds the listed holdings from nil, left to right.
            engine_sum = np.float32(0)
            for value in listed:
                engine_sum = np.float32(engine_sum + value)
            sum_rounding = abs(_exact(engine_sum) - listed_sum)
            total = _exact(share_like[i])
            if itemised > 0:
                behind = {WITHOUT: min(total, max(0, listed_sum))}
                behind[WITH] = total - behind[WITHOUT]
            else:
                behind = {WITHOUT: Fraction(0), WITH: total}
            cap = max(Fraction(0), min(_exact(isa_total[i]), total))
            if isas_exempt:
                rounding = sum_rounding if itemised > 0 else Fraction(0)
            else:
                # The float64 complement is exact here; the bound rounds it
                # once, to float32.
                bound = min(cap, max(0, behind[WITH]))
                rounding = abs(_exact(np.float32(float(bound))) - bound)
            holding = _exact(held[i])
            assert 0 <= holding <= cap, row
            assert abs(holding - min(cap, max(0, behind[holder_part]))) <= rounding, row
            if behind[holder_part] >= cap:
                assert holding == cap, row
            spacing = _exact(np.spacing(np.abs(share_like[i])))
            # The part without sale expenses is share_like_capital less the
            # other part: less than share_like_capital's spacing either side
            # of the engine's clamped listed sum, which bounds the balances
            # while the list names the ISAs. The part with sale expenses
            # stays within that spacing of the holdings behind it, which
            # bound them otherwise. So neither stored part falls short of the
            # holdings by enough to bound the balances itself.
            engine_behind = (
                min(total, max(0, _exact(engine_sum))) if itemised > 0 else 0
            )
            assert abs(_exact(parts[WITHOUT][i]) - engine_behind) < max(
                spacing, Fraction(2) ** -149
            ), row
            assert abs(_exact(parts[WITH][i]) - behind[WITH]) <= max(
                spacing, Fraction(2) ** -149
            ), row
            for name in (WITH, WITHOUT):
                assert abs(_exact(parts[name][i]) - behind[name]) <= (
                    spacing + sum_rounding
                ), (row, name)
            sale = set(_parameter(f"{UC_NODE}.sale_expenses.sources")) - dropped
            value = {
                name: Fraction(9, 10) if name in sale else Fraction(1)
                for name in counted
            }
            expected = sum(value[name] * behind[name] for name in counted)
            tolerance = (
                sum(abs(_exact(parts[name][i]) - behind[name]) for name in counted)
                + rounding
                + Fraction(3, 100)
                + _exact(np.spacing(np.float32(float(expected))))
            )
            assert abs(_exact(uc[i]) - expected) <= tolerance, (row, uc[i], expected)


def test_a_balance_the_complement_covers_keeps_its_whole_value():
    """A reform that lists directly held shares and trusts, not the ISAs, so
    the part with sale expenses holds them: corporate_wealth of £16,777,222,
    shares of £16,777,216 (2**24), trusts of £3 and a £3 ISA balance. The
    holdings sum to the corporate_wealth, so share_like_capital is
    £16,777,222, whose float32 spacing is £2. Shares and trusts sum to
    £16,777,219, which
    float32 rounds to £16,777,220, so the part with sale expenses is £2 and
    the part without £16,777,220. The holdings behind the part with sale
    expenses are £16,777,222 less £16,777,219, £3, which cover the balance,
    so the holder keeps all £3. With the part without sale expenses off
    UC's lists, UC counts 90% of the £2 part less the £3 balance, a pool
    below nil that it floors at nil, plus 90% of the balance: £2.70, 90% of
    the £3 behind the part. Bounded by the £2 part, the holder would keep
    £2, and UC would count £1.80. With both parts counted, UC counts the
    £16,777,220 in full and 90% of the £2 part, £16,777,221.80, which float32
    holds as £16,777,222."""
    situation = _sole_isa_holders([(16_777_222, 2**24, 3, 3)])
    exempt = {
        EXEMPT_NODE: {str(YEAR): ["directly_held_shares", "unit_and_investment_trusts"]}
    }
    for reform, uc in (
        (exempt, 16_777_222),
        ({**exempt, **_uc_lists_without(WITHOUT)}, np.float32(2.7)),
    ):
        sim = Simulation(situation=situation, reform=reform)
        assert sim.calculate("share_like_capital", YEAR)[0] == 16_777_222
        assert sim.calculate(WITH, YEAR)[0] == 2
        assert sim.calculate(WITHOUT, YEAR)[0] == 16_777_220
        assert sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)[0] == 3
        assert sim.calculate("uc_assessable_capital", YEAR)[0] == uc


def _holder_and_lodger(household, balance=5_000):
    """A holder with a stocks and shares ISA balance of ``balance`` and a
    lodger in separate working-age benefit units sharing £10,000 of savings,
    with ``household``'s inputs on the household. No household ISA total is
    stored, so stocks_and_shares_isa is the balance."""
    return {
        "people": {
            "holder": {
                "age": {YEAR: 30},
                "stocks_and_shares_isa_balance": {YEAR: balance},
            },
            "lodger": {"age": {YEAR: 30}},
        },
        "benunits": {
            "holder_unit": {"members": ["holder"]},
            "lodger_unit": {"members": ["lodger"]},
        },
        "households": {
            "home": {
                "members": ["holder", "lodger"],
                "savings": {YEAR: 10_000},
                **{name: {YEAR: value} for name, value in household.items()},
            }
        },
    }


@pytest.mark.parametrize(
    "household, reform, held, uc",
    [
        # The part without sale expenses entered as nil: the listed £5,000 ISA
        # would back the balance, but the part holds nothing, so the balance
        # holds nil and the pool counts the savings, £5,000 for each unit.
        # Bounded by the listed holdings alone, the holder would keep £5,000
        # and the pool fall to £5,000: [£7,500, £2,500].
        ({WITHOUT: 0}, None, 0, [5_000, 5_000]),
        # Entered as £2,000: the balance holds the £2,000 the part holds.
        ({WITHOUT: 2_000}, None, 2_000, [7_000, 5_000]),
        # The part with sale expenses entered as all £5,000 of
        # share_like_capital leaves nil in the part without, so the balance
        # holds nil and the pool counts £10,000 and 90% of £5,000: £7,250 for
        # each unit, not [£9,750, £4,750].
        ({WITH: 5_000}, None, 0, [7_250, 7_250]),
        # With the ISAs off the exempt list, the part with sale expenses
        # entered as nil: the £5,000 complement would back the balance, but
        # the part holds nothing, so the pool counts £10,000 and the £5,000
        # in the part without sale expenses: £7,500 for each unit.
        ({WITH: 0}, ISAS_WITH_SALE_EXPENSES, 0, [7_500, 7_500]),
    ],
)
def test_a_stored_part_short_of_its_holdings_bounds_the_balances(
    household, reform, held, uc
):
    """Invariant 10: where a direct input of either part leaves the stored
    part that holds the ISAs, nil or more in each case here, short of the
    holdings behind it, the balance holds no more than the part, so the pool
    never counts less than nil of it. Each shortfall here exceeds
    share_like_capital's float32 spacing;
    test_an_override_within_rounding_still_bounds_the_balances covers
    shortfalls within it."""
    sim = Simulation(situation=_holder_and_lodger(household), reform=reform)
    part = WITHOUT if reform is None else WITH
    stored = sim.calculate(part, YEAR)[0]
    holding = sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)
    assert list(holding) == [held, 0]
    assert holding[0] <= stored
    assert list(sim.calculate("uc_assessable_capital", YEAR)) == uc


def _returning(name, value):
    """A structural reform that replaces the formula of the household
    variable ``name`` with one giving ``value``."""

    class replaced(Variable):
        label = name
        entity = Household
        definition_period = "year"
        value_type = float

        def formula(household, period, parameters):
            return household.filled_array(value)

    replaced.__name__ = name

    class Replace(Reform):
        def apply(self):
            self.update_variable(replaced)

    return Replace


class _NeutraliseWithout(Reform):
    def apply(self):
        self.neutralize_variable(WITHOUT)


class _WithoutByAnotherFormula(Reform):
    """Replaces the part without sale expenses' formula with another that
    gives the same values: share_like_capital less the other part."""

    def apply(self):
        class share_like_capital_without_sale_expenses(Variable):
            label = "share-like capital without expenses of sale"
            entity = Household
            definition_period = "year"
            value_type = float

            def formula(household, period, parameters):
                return household("share_like_capital", period) - household(WITH, period)

        self.update_variable(share_like_capital_without_sale_expenses)


# share_like_capital of £8,388,608 (2**23), whose float32 spacing is £1,
# beside £8,388,607 of directly held shares or of trusts.
SPACING_SHARES = {"corporate_wealth": 2**23, "directly_held_shares": 2**23 - 1}
SPACING_TRUSTS = {"corporate_wealth": 2**23, "unit_and_investment_trusts": 2**23 - 1}
BASELINE_ROUTE = _uc_lists_without(WITH)
REFORM_ROUTE = {**ISAS_WITH_SALE_EXPENSES, **_uc_lists_without(WITHOUT)}


@pytest.mark.parametrize(
    "household, reform, part",
    [
        ({**SPACING_SHARES, WITHOUT: 0}, BASELINE_ROUTE, WITHOUT),
        (SPACING_SHARES, (BASELINE_ROUTE, _returning(WITHOUT, 0)), WITHOUT),
        (SPACING_SHARES, (BASELINE_ROUTE, _NeutraliseWithout), WITHOUT),
        (SPACING_SHARES, (BASELINE_ROUTE, _returning(WITH, 2**23)), WITHOUT),
        ({**SPACING_TRUSTS, WITH: 0}, REFORM_ROUTE, WITH),
        (SPACING_TRUSTS, (REFORM_ROUTE, _returning(WITH, 0)), WITH),
    ],
    ids=[
        "without_entered_as_nil",
        "without_replaced_by_nil",
        "without_neutralised",
        "with_replaced_by_the_total",
        "isas_with_sale_expenses_with_entered_as_nil",
        "isas_with_sale_expenses_with_replaced_by_nil",
    ],
)
def test_an_override_within_rounding_still_bounds_the_balances(household, reform, part):
    """Review r3's witnesses, where a direct input or a replaced or
    neutralised formula leaves the stored part that holds the ISAs £1 short
    of the holdings behind it, within share_like_capital's £1 float32
    spacing. The holder still keeps nothing the part does not hold.

    The holder's balance is £1, and the household has £8,388,608 (2**23) of
    corporate_wealth and share_like_capital. Directly held shares of
    £8,388,607 leave the listed £1 ISA behind the part without sale
    expenses, which is nil: entered as nil, given by a formula replaced to
    give nil or neutralised, or left as share_like_capital less a part with
    sale expenses replaced to give all £8,388,608. With the ISAs off the
    exempt list and trusts of £8,388,607 instead of the shares, the £1
    complement stands behind the part with sale expenses, entered or
    replaced as nil.

    The balance holds nil. With the other part off UC's lists, the pool is
    the £10,000 of savings, £5,000 for each unit. Bounded by the holdings
    alone, the holder kept £1 and the pool netted it from the empty part:
    [£5,000.50, £4,999.50], or with the ISAs valued less 10%, [£5,000.45,
    £4,999.55]."""
    sim = Simulation(situation=_holder_and_lodger(household, balance=1), reform=reform)
    assert sim.calculate("share_like_capital", YEAR)[0] == 2**23
    assert sim.calculate(part, YEAR)[0] == 0
    held = sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)
    assert list(held) == [0, 0]
    assert list(sim.calculate("uc_assessable_capital", YEAR)) == [5_000, 5_000]


def test_only_a_split_that_differs_from_the_formulas_loses_the_rounding():
    """A reform that replaces a part's formula with one giving the same
    values changes nothing, while an input of the part that does not hold
    the ISAs, which leaves the part that does as its formula gives it,
    still makes that part bound the balances.

    1. A sole holder's £100.01 balance in £20,000.01 of corporate_wealth,
       as in test_a_balance_its_listed_holdings_cover_keeps_its_whole_value,
       with the formula of the part without sale expenses replaced by one
       giving share_like_capital less the other part: the split is the
       formulas', so the holder keeps the whole balance against the
       100.009765625 part, and UC counts £18,010.01.
    2. The two-name list of
       test_a_balance_the_complement_covers_keeps_its_whole_value, where
       the £2 part with sale expenses holds the ISAs and £3 of holdings
       stand behind it, with the same replacement: the holder keeps all £3,
       and with the part without sale expenses off UC's lists, UC counts
       £2.70. With that part entered as nil instead, the split differs from
       the formulas', so the stored £2 part bounds the balance: the holder
       keeps £2, and UC counts 90% of the £2 part less the £2 balance, nil,
       plus 90% of the balance: £1.80."""
    rounding = {
        "people": {
            "holder": {
                "age": {YEAR: 30},
                "stocks_and_shares_isa_balance": {YEAR: 100.01},
            }
        },
        "benunits": {"holder_unit": {"members": ["holder"]}},
        "households": {
            "home": {"members": ["holder"], "corporate_wealth": {YEAR: 20_000.01}}
        },
    }
    sim = Simulation(situation=rounding, reform=_WithoutByAnotherFormula)
    assert sim.calculate(WITHOUT, YEAR)[0] == np.float32(100.009765625)
    held = sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)
    assert list(held) == [np.float32(100.01)]
    uc = sim.calculate("uc_assessable_capital", YEAR)
    assert list(uc) == [np.float32(18_010.01)]

    exempt = {
        EXEMPT_NODE: {str(YEAR): ["directly_held_shares", "unit_and_investment_trusts"]}
    }
    lists = {**exempt, **_uc_lists_without(WITHOUT)}
    complement = _sole_isa_holders([(16_777_222, 2**24, 3, 3)])
    entered = _sole_isa_holders([(16_777_222, 2**24, 3, 3)])
    entered["households"]["h0"][WITHOUT] = {YEAR: 0.0}
    for situation, reform, without, holding, capital in (
        (complement, (lists, _WithoutByAnotherFormula), 16_777_220, 3, 2.7),
        (entered, lists, 0, 2, 1.8),
    ):
        sim = Simulation(situation=situation, reform=reform)
        assert sim.calculate(WITH, YEAR)[0] == 2
        assert sim.calculate(WITHOUT, YEAR)[0] == without
        held = sim.calculate("stocks_and_shares_isa_countable_capital", YEAR)
        assert held[0] == holding
        uc = sim.calculate("uc_assessable_capital", YEAR)
        assert uc[0] == np.float32(capital)


def test_the_exempt_list_starts_with_the_first_capital_list():
    exempt = system.parameters.gov.dwp.share_like_capital.without_sale_expenses
    first = min(
        min(entry.instant_str for entry in _node(f"{node}.sources").values_list)
        for node in NODES.values()
    )
    assert first == "1996-10-07"
    assert min(entry.instant_str for entry in exempt.values_list) == first


@pytest.mark.parametrize(
    "variable", ["income_support_assessable_capital", "jsa_income_assessable_capital"]
)
def test_legacy_capital_before_universal_credit(variable):
    """2012: the legacy lists apply, and so does the exempt list (from 1996)."""
    situation = _situation([{"savings": 1_000, "corporate_wealth": 12_000}], age=30)
    for entity in situation.values():
        for name, values in entity.items():
            for key, by_year in list(values.items()):
                if isinstance(by_year, dict) and YEAR in by_year:
                    values[key] = {2012: by_year[YEAR]}
    capital = Simulation(situation=situation).calculate(variable, 2012)[0]
    assert capital == pytest.approx(11_800)


@SETTINGS
@given(
    st.lists(st.tuples(money, signed_money), min_size=1, max_size=30),
)
def test_unitemised_inputs_match_the_lists_before_itemising(rows):
    households = [{"savings": s, "corporate_wealth": cw} for s, cw in rows]
    households += [
        {"savings": 6_001, "corporate_wealth": -2},
        {"savings": 0, "corporate_wealth": 17_777.78},  # 90% is £16,000.002
    ]
    itemised = Simulation(situation=_situation(households))
    unitemised = Simulation(situation=_situation(households), reform=UNITEMISED_REFORM)
    # The two sides must differ while the reform lasts, in every means test, or
    # the comparison below would say nothing.
    for node in NODES.values():
        for name in ("sources", "sale_expenses.sources"):
            path = f"{node}.{name}"
            law, reformed = (
                sim.tax_benefit_system.parameters.get_child(path)
                for sim in (itemised, unitemised)
            )
            for year in (YEAR, YEAR + 1, YEAR + 2):
                day = f"{year}-01-01"
                assert WITH in law(day), (path, year)
                expected = law(day) if year == YEAR + 2 else _unitemised(law(day))
                assert list(reformed(day)) == list(expected), (path, year)
    # A projected year as well, where the inputs are uprated, and the first
    # year after the reform, which must be back on current law. Each period is
    # the first that its copies are asked for.
    for period in (
        YEAR,
        f"{YEAR}-01",
        YEAR + 1,
        f"{YEAR + 1}-01",
        YEAR + 2,
        f"{YEAR + 2}-01",
    ):
        new = _read(_fresh(itemised), period)
        old = _read(_fresh(unitemised), period)
        for variable in (*NODES, "is_uc_eligible"):
            assert np.array_equal(new[variable], old[variable]), (variable, period)


@SETTINGS
@given(
    st.lists(st.tuples(money, st.tuples(money, money, money)), min_size=1, max_size=30)
)
def test_a_consistent_split_exempts_trusts_and_isas(rows):
    households = [
        {
            "savings": savings,
            "corporate_wealth": float(sum(components)),
            **dict(zip(COMPONENTS, components)),
        }
        for savings, components in rows
    ]
    itemised = Simulation(situation=_situation(households, age=30))
    new = _read(_fresh(itemised))
    old = _results(households, reform=UNITEMISED_REFORM, age=30)
    for i, (_, (_, trusts, isa)) in enumerate(rows):
        exempt = np.float32(trusts) + np.float32(isa)
        assert new["uc_assessable_capital"][i] - old["uc_assessable_capital"][
            i
        ] == pytest.approx(LEGAL_RATE * exempt, rel=1e-5, abs=0.05)
    # Uprated separately in float32, the components still round to their
    # aggregate in a projected year, so share-like capital is the aggregate.
    sim = _fresh(itemised)
    for year in (YEAR, YEAR + 1):
        assert np.array_equal(
            sim.calculate("share_like_capital", year),
            sim.calculate("corporate_wealth", year),
        ), year


def test_components_alone_are_valued_by_type():
    households = [
        {
            "savings": 1_000,
            "directly_held_shares": 4_000,
            "unit_and_investment_trusts": 3_000,
            "stocks_and_shares_isa": 5_000,
        }
    ]
    got = _results(households, age=30)
    assert got["share_like_capital"][0] == 12_000
    assert got[WITH][0] == 4_000 and got[WITHOUT][0] == 8_000
    # £1,000 + 90% of £4,000 + £3,000 + £5,000.
    assert got["uc_assessable_capital"][0] == pytest.approx(12_600)


def test_a_component_penny_at_the_limit_counts():
    """A penny of shares with no corporate_wealth counts like a penny of it."""
    as_component = [{"savings": 16_000, "directly_held_shares": 0.01}]
    as_aggregate = [{"savings": 16_000, "corporate_wealth": 0.01}]
    for period in (YEAR, f"{YEAR}-01"):
        component = _results(as_component, period=period, age=30)
        aggregate = _results(as_aggregate, period=period, age=30)
        assert component["share_like_capital"][0] == np.float32(0.01)
        for variable in (*NODES, "is_uc_eligible"):
            assert np.array_equal(component[variable], aggregate[variable]), variable
        assert not component["is_uc_eligible"][0]


def test_a_genuine_excess_over_the_aggregate_counts():
    """Ten pence of components above the aggregate is a holding, not rounding."""
    households = [
        {
            "corporate_wealth": 16_000,
            "directly_held_shares": 10_000.10,
            "stocks_and_shares_isa": 6_000,
        }
    ]
    assert _results(households)["share_like_capital"][0] == np.float32(16_000.10)


def test_float32_rounding_at_the_limit_keeps_the_aggregate():
    """Components whose float32 sum overshoots £16,000 by a fraction of a
    penny keep the aggregate; an unitemised penny at the limit counts as
    before itemising."""
    split = [
        {
            "corporate_wealth": 16_000,
            "directly_held_shares": 6_744.81,
            "unit_and_investment_trusts": 6_581.24,
            "stocks_and_shares_isa": 2_673.95,
        }
    ]
    itemised = np.float32(
        np.float32(np.float32(6_744.81) + np.float32(6_581.24)) + np.float32(2_673.95)
    )
    assert itemised > np.float32(16_000)
    assert _results(split)["share_like_capital"][0] == 16_000
    unitemised = [
        {"savings": 15_999.99, "corporate_wealth": 0.01},
        {"savings": 6_001, "corporate_wealth": -2},
    ]
    for period in (YEAR, f"{YEAR}-01"):
        new = _results(unitemised, period=period)
        old = _results(unitemised, reform=UNITEMISED_REFORM, period=period)
        for variable in (*NODES, "is_uc_eligible"):
            assert np.array_equal(new[variable], old[variable]), (variable, period)


def test_one_unit_of_float32_rounding_above_a_power_of_two_keeps_the_aggregate():
    """Pence-valued components whose float32 sum lands one unit in the last place
    (£0.00195) above £16,384.01: more than 1e-7 of the value, less than 1e-6."""
    households = [
        {
            "corporate_wealth": 16_384.01,
            "directly_held_shares": 16_015.98,
            "unit_and_investment_trusts": 286.98,
            "stocks_and_shares_isa": 81.05,
        }
    ]
    itemised = np.float32(
        np.float32(np.float32(16_015.98) + np.float32(286.98)) + np.float32(81.05)
    )
    assert itemised - np.float32(16_384.01) == np.float32(0.001953125)
    assert _results(households)["share_like_capital"][0] == np.float32(16_384.01)


def test_a_disregarded_company_holding_leaves_the_part_with_sale_expenses():
    """UC reg 77(2): the owner's £30,000 holding leaves the pool at the 90% its
    shares are counted at, whether it was entered within corporate_wealth or
    as directly held shares. Two unreported adults share £10,000 of savings."""
    from policyengine_uk.variables.gov.dwp.universal_credit.household_uc_company_holding_pool_scale import (
        HOLDINGS_SOURCE,
    )

    node = NODES["uc_assessable_capital"]
    assert HOLDINGS_SOURCE in _parameter(f"{node}.sources")
    assert HOLDINGS_SOURCE in _parameter(f"{node}.sale_expenses.sources")
    for shares in ({"corporate_wealth": 30_000}, {"directly_held_shares": 30_000}):
        situation = {
            "people": {
                "owner": {
                    "age": {YEAR: 40},
                    "stands_as_sole_owner_or_partner_of_company": {YEAR: True},
                    "owned_company_carries_on_trade": {YEAR: True},
                    "owned_company_holding_value": {YEAR: 30_000},
                },
                "lodger": {"age": {YEAR: 30}},
            },
            "benunits": {
                "owner_unit": {"members": ["owner"]},
                "lodger_unit": {"members": ["lodger"]},
            },
            "households": {
                "household": {
                    "members": ["owner", "lodger"],
                    "savings": {YEAR: 10_000},
                    **{name: {YEAR: value} for name, value in shares.items()},
                }
            },
        }
        sim = Simulation(situation=situation)
        assert sim.calculate("household_uc_company_holding_pool_scale", YEAR)[0] == 1
        # The pool counts the shares at 90%, and the holding leaves it at that.
        assert sim.calculate("household_uc_pool_company_holdings", YEAR)[0] == 27_000
        assert list(sim.calculate("uc_assessable_capital", YEAR)) == [5_000, 5_000]


def test_a_holding_leaves_no_pool_that_stops_counting_the_part_with_sale_expenses():
    """UC reg 77(2), after a reform drops share_like_capital_with_sale_expenses
    from UC's sources and sale-expense list. The household holds £30,000 of
    directly held shares and £10,000 of unit trusts, so the part with sale
    expenses is £30,000 and the part without £10,000. The owner's £30,000
    holding is shares, inside the part the pool no longer counts, so none of
    it leaves the pool: the pool is the £10,000 of trusts at full value,
    £5,000 for the owner's unit and £5,000 for the lodger's. Budgeted against
    the uncounted part, the holding would take all £10,000 of trusts out of
    the pool and leave both units nil.

    With a £40,000 report for the owner's unit, the owner's own assessment
    still takes the £30,000 holding off it, £10,000, and the report consumes
    the £10,000 pool, leaving the lodger nil."""
    node = NODES["uc_assessable_capital"]
    reform = {
        f"{node}.{name}": {
            str(YEAR): [
                source for source in _parameter(f"{node}.{name}") if source != WITH
            ]
        }
        for name in ("sources", "sale_expenses.sources")
    }
    for report, expected in ((None, [5_000, 5_000]), (40_000, [10_000, 0])):
        owner_unit = {"members": ["owner"]}
        if report is not None:
            owner_unit["benunit_reported_capital"] = {YEAR: report}
        situation = {
            "people": {
                "owner": {
                    "age": {YEAR: 40},
                    "stands_as_sole_owner_or_partner_of_company": {YEAR: True},
                    "owned_company_carries_on_trade": {YEAR: True},
                    "owned_company_holding_value": {YEAR: 30_000},
                },
                "lodger": {"age": {YEAR: 30}},
            },
            "benunits": {
                "owner_unit": owner_unit,
                "lodger_unit": {"members": ["lodger"]},
            },
            "households": {
                "household": {
                    "members": ["owner", "lodger"],
                    "directly_held_shares": {YEAR: 30_000},
                    "unit_and_investment_trusts": {YEAR: 10_000},
                }
            },
        }
        sim = Simulation(situation=situation, reform=reform)
        assert sim.calculate(WITH, YEAR)[0] == 30_000
        assert sim.calculate(WITHOUT, YEAR)[0] == 10_000
        assert sim.calculate("household_uc_company_holding_pool_scale", YEAR)[0] == 0
        assert sim.calculate("household_uc_pool_company_holdings", YEAR)[0] == 0
        assert list(sim.calculate("uc_assessable_capital", YEAR)) == expected, report


def test_company_holding_backing_reserves_the_signed_sum_of_other_funds():
    situation = _situation(
        [
            {
                "savings": 14_000,
                "directly_held_shares": 30_000,
                "unit_and_investment_trusts": 5_000,
                "stocks_and_shares_isa": -5_000,
            }
        ],
        age=40,
    )
    situation["people"]["p0"].update(
        {
            "stands_as_sole_owner_or_partner_of_company": {YEAR: True},
            "owned_company_carries_on_trade": {YEAR: True},
            "owned_company_holding_value": {YEAR: 30_000},
            "owned_company_capital": {YEAR: 0},
        }
    )
    sim = Simulation(situation=situation, reform={EXEMPT_NODE: {str(YEAR): []}})
    # The other funds net to nil. All £30,000 in the pool backs the holding.
    assert sim.calculate("uc_assessable_capital", YEAR)[0] == 14_000
    assert sim.calculate("is_uc_eligible", YEAR)[0]


@pytest.mark.parametrize(
    ("omitted", "exempt", "assets"),
    [
        pytest.param(
            WITH,
            ["unit_and_investment_trusts"],
            {WITHOUT: 0},
            id="with-expenses-omitted",
        ),
        pytest.param(
            WITHOUT,
            ["directly_held_shares"],
            {WITH: 0, "directly_held_shares": 5_000},
            id="without-expenses-omitted",
        ),
    ],
)
def test_missing_omitted_share_source_cannot_contaminate_uc_capital(
    omitted, exempt, assets
):
    situation = _situation([{"savings": 10_000, **assets}], age=40)
    reform = {**_uc_lists_without(omitted), EXEMPT_NODE: {str(YEAR): exempt}}
    sim = Simulation(situation=situation, reform=(reform, _returning(omitted, np.nan)))
    assert sim.calculate("uc_assessable_capital", YEAR)[0] == 10_000


@pytest.mark.parametrize("missing", [WITH, WITHOUT])
def test_missing_counted_shares_do_not_reduce_a_complete_override(missing):
    situation = _situation([{}], age=40)
    situation["benunits"]["b0"]["uc_reported_capital"] = {YEAR: 10_000}
    sim = Simulation(situation=situation, reform=_returning(missing, np.nan))
    assert sim.calculate("uc_assessable_capital", YEAR)[0] == 10_000
    assert sim.calculate("household_uc_reported_financial_capital", YEAR)[0] == 10_000
    assert sim.calculate("household_uc_pool_company_holdings", YEAR)[0] == 0


def test_a_known_omitted_source_still_identifies_the_holding_backing():
    situation = _situation(
        [
            {
                "savings": 10_000,
                "corporate_wealth": 10_000,
                "directly_held_shares": 5_000,
            }
        ],
        age=40,
    )
    situation["people"]["p0"].update(
        {
            "stands_as_sole_owner_or_partner_of_company": {YEAR: True},
            "owned_company_carries_on_trade": {YEAR: True},
            "owned_company_holding_value": {YEAR: 5_000},
            "owned_company_capital": {YEAR: 0},
        }
    )
    reform = {
        **_uc_lists_without(WITH),
        EXEMPT_NODE: {str(YEAR): ["directly_held_shares"]},
    }
    sim = Simulation(situation=situation, reform=reform)
    # The £5,000 omitted share balance backs the holding before the exempt
    # directly held shares, leaving those shares and the savings in the pool.
    assert sim.calculate("uc_assessable_capital", YEAR)[0] == 15_000


ROUNDS_DOWN = {
    "uc_assessable_capital": False,
    "housing_benefit_assessable_capital": False,
    "income_support_assessable_capital": True,
    "jsa_income_assessable_capital": True,
    "esa_income_assessable_capital": True,
    "pension_credit_assessable_capital": True,
}
pennies = st.integers(min_value=0, max_value=2_000_000)


@settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    st.lists(
        st.tuples(
            pennies,
            pennies,
            pennies,
            pennies,
            pennies,
            st.sampled_from([30, 70]),
            st.booleans(),
        ),
        min_size=1,
        max_size=20,
    )
)
# £1,000 of savings, £3,000 in a cash ISA, £3,000 of unit trusts and a £5,000
# stocks-and-shares ISA in full, and 90% of £4,000 of shares: £15,600.
@example([(100_000, 300_000, 400_000, 300_000, 500_000, 30, False)])
# Income Support counts £16,834.13.
@example([(510_510, 1_046_019, 2_051, 437, 124_602, 30, True)])
# Income Support counts £37,747.34.
@example([(1_813_184, 40_164, 988_571, 7_260, 1_024_413, 30, False)])
def test_itemised_holdings_are_valued_by_type_in_every_means_test(rows):
    """Given only itemised holdings, with the ISAs held as the person's own
    balances, each of the six DWP means tests counts savings, a cash ISA, unit
    trusts and a stocks-and-shares ISA in full and directly held shares less
    10%, rounded by the programme's rule. Compare the result with the stored
    form of the exact integer-pence expectation."""
    people, benunits, homes = {}, {}, {}
    for i, (savings, cash_isa, shares, trusts, isa, age, claims_uc) in enumerate(rows):
        people[f"p{i}"] = {
            "age": {YEAR: age},
            "cash_isa_balance": {YEAR: cash_isa / 100},
            "stocks_and_shares_isa_balance": {YEAR: isa / 100},
        }
        benunits[f"b{i}"] = {
            "members": [f"p{i}"],
            "would_claim_uc": {YEAR: claims_uc},
        }
        homes[f"h{i}"] = {
            "members": [f"p{i}"],
            "savings": {YEAR: savings / 100},
            "directly_held_shares": {YEAR: shares / 100},
            "unit_and_investment_trusts": {YEAR: trusts / 100},
        }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": homes}
    )
    passported = sim.calculate("housing_benefit_on_passporting_benefit", YEAR)
    for variable, round_down in ROUNDS_DOWN.items():
        values = sim.calculate(variable, YEAR)
        for i, (savings, cash_isa, shares, trusts, isa, age, _) in enumerate(rows):
            if variable == "pension_credit_assessable_capital":
                if age < 67:
                    continue
            elif age >= 67 or (
                variable == "housing_benefit_assessable_capital" and passported[i]
            ):
                continue
            share_pence = (9 * shares + (0 if round_down else 5)) // 10
            expected = (savings + cash_isa + trusts + isa + share_pence) / 100
            assert values[i] == np.float32(expected), (
                variable,
                rows[i],
                values[i],
            )


@pytest.mark.parametrize(
    ("corporate", "direct", "trusts", "report", "report_amount", "expected"),
    [
        pytest.param(0, 30_000, 0, None, 0, [5_000, 5_000], id="itemised-no-report"),
        pytest.param(
            0,
            30_000,
            0,
            "benunit_reported_capital",
            30_000,
            [0, 10_000],
            id="itemised-financial-report",
        ),
        pytest.param(
            0,
            30_000,
            0,
            "uc_reported_capital",
            30_000,
            [0, 10_000],
            id="itemised-complete-override",
        ),
        pytest.param(30_001, 1, 0, None, 0, [5_000.50, 5_000.50], id="mixed-no-report"),
        pytest.param(
            30_001,
            1,
            0,
            "benunit_reported_capital",
            30_000,
            [0, 10_001],
            id="mixed-financial-report",
        ),
        pytest.param(
            30_001,
            1,
            0,
            "uc_reported_capital",
            28_000,
            [1_000, 9_001],
            id="mixed-complete-override",
        ),
        pytest.param(
            30_001,
            2,
            0,
            "uc_reported_capital",
            28_000,
            [999.90, 9_001.10],
            id="holding-spans-both-sources",
        ),
        pytest.param(30_001, 2, 5_000, None, 0, [7_250, 7_250], id="unrelated-trusts"),
    ],
)
def test_company_holdings_follow_reclassified_shares(
    corporate, direct, trusts, report, report_amount, expected
):
    year = "2025"
    owner_unit = {"members": ["owner"]}
    if report is not None:
        owner_unit[report] = {year: report_amount}
    situation = {
        "people": {
            "owner": {
                "age": {year: 40},
                "stands_as_sole_owner_or_partner_of_company": {year: True},
                "owned_company_carries_on_trade": {year: True},
                "owned_company_holding_value": {year: 30_000},
                "owned_company_capital": {year: 0},
            },
            "lodger": {"age": {year: 30}},
        },
        "benunits": {
            "owner_unit": owner_unit,
            "lodger_unit": {"members": ["lodger"]},
        },
        "households": {
            "home": {
                "members": ["owner", "lodger"],
                "corporate_wealth": {year: corporate},
                "directly_held_shares": {year: direct},
                "unit_and_investment_trusts": {year: trusts},
                "savings": {year: 10_000},
            },
        },
    }
    sim = Simulation(
        situation=situation,
        reform={
            "gov.dwp.share_like_capital.without_sale_expenses": {
                year: ["directly_held_shares"],
            }
        },
    )
    np.testing.assert_array_equal(
        sim.calculate("uc_assessable_capital", year),
        np.asarray(expected, dtype=np.float32),
    )
    np.testing.assert_array_equal(sim.calculate("is_uc_eligible", year), [True, True])


def test_reporting_and_unreported_holders_share_each_backing_source():
    year = "2025"
    owner = {
        "age": {year: 40},
        "stands_as_sole_owner_or_partner_of_company": {year: True},
        "owned_company_carries_on_trade": {year: True},
        "owned_company_holding_value": {year: 15_000},
        "owned_company_capital": {year: 0},
    }
    situation = {
        "people": {
            "reporting_owner": owner,
            "unreported_owner": owner,
            "lodger": {"age": {year: 30}},
        },
        "benunits": {
            "reporting": {
                "members": ["reporting_owner"],
                "uc_reported_capital": {year: 15_000},
            },
            "unreported": {"members": ["unreported_owner"]},
            "lodger": {"members": ["lodger"]},
        },
        "households": {
            "home": {
                "members": ["reporting_owner", "unreported_owner", "lodger"],
                "corporate_wealth": {year: 30_000},
                "directly_held_shares": {year: 10_000},
                "savings": {year: 10_000},
            }
        },
    }
    sim = Simulation(
        situation=situation,
        reform={
            "gov.dwp.share_like_capital.without_sale_expenses": {
                year: ["directly_held_shares"],
            }
        },
    )
    # Each holding draws £10,000 at 90% and £5,000 at face value. The override
    # takes £1,000 of savings, leaving £9,000 for the two unreported units.
    np.testing.assert_array_equal(
        sim.calculate("uc_assessable_capital", year), [1_000, 4_500, 4_500]
    )


def test_a_person_isa_is_removed_before_valuing_the_remaining_share_pennies():
    situation = _sole_isa_holders([(0, 0.15, 0, 0.11)])
    household = situation["households"]["h0"]
    household[WITH] = {YEAR: 0.26}
    household["savings"] = {YEAR: 15_999.77}
    sim = Simulation(situation=situation, reform=ISAS_WITH_SALE_EXPENSES)
    # The holder's ISA counts at 10p. The remaining 15p counts at 14p.
    assert sim.calculate("uc_assessable_capital", YEAR)[0] == np.float32(16_000.01)
    assert not sim.calculate("is_uc_eligible", YEAR)[0]


def test_a_supplied_share_split_keeps_the_bound_and_uses_the_stored_value():
    situation = _sole_isa_holders([(0, 0.15, 0.11, 0)])
    year = YEAR
    home = situation["households"]["h0"]
    home["savings"] = {year: 15_999.76}
    baseline = Simulation(situation=situation)
    with_expenses = baseline.calculate(WITH, year)[0]
    home[WITH] = {year: float(with_expenses)}
    supplied = Simulation(situation=situation)

    assert supplied.calculate(WITH, year)[0] == with_expenses
    np.testing.assert_array_equal(
        supplied.calculate("stocks_and_shares_isa_countable_capital", year),
        baseline.calculate("stocks_and_shares_isa_countable_capital", year),
    )
    assert baseline.calculate("uc_assessable_capital", year)[0] == np.float32(16_000.01)
    assert supplied.calculate("uc_assessable_capital", year)[0] == 16_000
    assert not baseline.calculate("is_uc_eligible", year)[0]
    assert supplied.calculate("is_uc_eligible", year)[0]


def test_split_documentation_distinguishes_isa_backing_from_capital_valuation():
    split_documentation = " ".join(formula_split.__doc__.split())
    assert "Matching stored split amounts preserve the ISA backing bound." in (
        split_documentation
    )
    assert "Assessable capital can differ" in split_documentation


def test_uc_report_documentation_distinguishes_the_two_input_contracts():
    assessment = uc_assessable_capital.documentation
    override = uc_reported_capital.documentation
    assert "gross holding from a financial report" in assessment
    assert "source-valued holding from a complete override" in assessment
    assert "counted share sources backing the holding" in override
    assert "reclassified directly held shares" in override


def test_uc_sources_describe_both_company_backing_sources_and_reports():
    description = " ".join(_node(f"{UC_NODE}.sources").description.split())
    assert "shares with sale expenses" in description
    assert "reclassified directly held shares" in description
    assert "gross holding from a financial report" in description
    assert "reduction in assessed share value from a complete override" in description
