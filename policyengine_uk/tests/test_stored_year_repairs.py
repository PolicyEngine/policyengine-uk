"""Annual entries, last year's parental pay and edits to critical-worker pay."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_childcare_critical_worker_income_limit import (
    HOURS,
    TOP_UP,
    adult,
    child,
)
from policyengine_uk.utils.household_subset import household_subset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def homes(year, families, married=False):
    people, units, households = {}, {}, {}
    for i, family in enumerate(families):
        members = []
        for j, facts in enumerate(family):
            name = f"p{i}_{j}"
            members.append(name)
            people[name] = {
                k: v if isinstance(v, dict) else {year: v} for k, v in facts.items()
            }
        units[f"b{i}"] = {"members": members}
        if married:
            units[f"b{i}"]["is_married"] = {year: True}
        households[f"h{i}"] = {"members": members, "region": {year: "LONDON"}}
    return Simulation(
        situation=dict(people=people, benunits=units, households=households)
    )


@pytest.mark.parametrize("when", [2026, "month:2026-01:12"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("kind,cash", [("paternity", 187.18), ("maternity", 5000)])
def test_last_years_pay_ends_beside_a_neighbours_weeks(when, reverse, kind, cash):
    pay = f"statutory_{kind}_pay"
    parent = {
        "age": 34,
        pay + "_average_weekly_earnings": 500,
        pay + "_continuous_employment": True,
        pay + "_qualifying_year": 2026,
    }
    if kind == "paternity":
        parent[pay + "_paid_weeks"] = {when: 10 / 7}
    else:
        parent[pay + "_earnings_related_weeks"] = {when: 24 / 7}
        parent[pay + "_later_weeks"] = {when: 74 / 7}
    families = [[parent], [{"age": 32, pay: {2025: cash}}]]
    sim = homes(2026, families[::-1] if reverse else families)
    received = sim.calculate(pay + "_received", 2026)
    # Cash entered for 2025 says nothing about 2026, as in test_parental_pay_carry.
    assert received[0 if reverse else 1] == 0
    if kind == "paternity":
        # £194.32 plus three days at £27.76.
        assert received[1 if reverse else 0] == pytest.approx(277.6000, abs=0.001)


def savers(year, when, amounts):
    return homes(
        year,
        [
            [
                {
                    "age": 41,
                    "employment_income": {when: pay},
                    "savings_interest_income": 9000,
                    "dividend_income": 1570,
                },
                {"age": 39},
            ]
            for pay in amounts
        ],
        married=True,
    )


@pytest.mark.parametrize("year", range(2023, 2027))
@pytest.mark.parametrize("months", [False, True])
def test_saver_both_sides(year, months):
    when = f"month:{year}-01:12" if months else year
    offsets = [-0.031, -0.001, 0, 0.001] + [
        sign * p / 100 for sign in (-1, 1) for p in range(1, 5)
    ]
    sim = savers(year, when, [40200 + d for d in offsets])
    # ITA s10 and s55B: £37,700 x 20% less £252 through the limit.
    # Above it, deduct £500 savings and £1,000/£500 dividends from £38,200.
    above = 7340.0000 if year == 2023 else 7440.0000
    expected = [round((7288.0000 if d <= 0 else above) + d * 0.2, 4) for d in offsets]
    assert sim.calculate("income_tax", year)[::2] == pytest.approx(expected, abs=0.001)
    assert sim.calculate("marriage_allowance_tax_reduction", year)[::2].tolist() == [
        252 if d <= 0 else 0 for d in offsets
    ]


def workers(when, pairs):
    return homes(2020, [[adult({when: pay}, extra), child()] for pay, extra in pairs])


@pytest.mark.parametrize("when", [2020, "month:2020-01:12"])
@pytest.mark.parametrize("calculated", [False, True])
@pytest.mark.parametrize("branch", [False, True])
def test_replace_pay(when, calculated, branch):
    original = workers(when, [(140000.01, 40000.01)])

    def total(sim):
        return sim.calculate(TOP_UP, 2020, map_to="benunit")[0]

    if calculated:
        assert total(original) == 1500.0000
    sim = original.get_branch("edited") if branch else original
    sim.set_input("employment_income", 2020, [140000.02, 0])
    # £100,000.01 without the extra exceeds reg 15's limit.
    assert total(sim) == 0.0000
    if branch:
        assert total(original) == 1500.0000


@pytest.mark.parametrize("when", [2020, "month:2020-01:12"])
@pytest.mark.parametrize("copies", [1, 2])
@pytest.mark.parametrize(
    "pairs, award",
    [
        # Without the extra work the second parent has £100,000.00, which is
        # within reg 15's limit: three quarters at £500.
        ([(110000, 15000), (140000.01, 40000.01)], 1500.0000),
        ([(140000.02, 40000.01), (140000.01, 40000.01)], 1500.0000),
        # Here the second parent has £100,000.01.
        ([(140000.01, 40000.01), (140000.02, 40000.01)], 0.0000),
    ],
)
def test_selected_households_keep_their_own_pennies(when, copies, pairs, award):
    sim = workers(when, pairs)
    second = np.array([False, False, True, True])
    with household_subset(sim, "second", second, copies=copies) as subset:
        held = subset.simulation.calculate(TOP_UP, 2020, map_to="benunit")
        assert held.tolist() == [award] * copies
    assert sim.calculate(TOP_UP, 2020, map_to="benunit")[1] == award


@pytest.mark.parametrize("when", [2020, "month:2020-01:12"])
def test_whole_pence(when):
    # The model rounds to whole pence before testing eligibility. This gives
    # three £500 quarters in the first case and 380 hours at £5.88 in the
    # second. Applying the law to the exact amounts gives zero for each:
    # £100,000.001 exceeds the limit, and exactly half is not mainly.
    sim = workers(when, [(140000.011, 40000.01), (140000.01, 20000.005)])
    assert sim.calculate(TOP_UP, 2020, map_to="benunit").tolist() == [1500.0000, 0.0000]
    assert sim.calculate(HOURS, 2020, map_to="benunit") == pytest.approx(
        [2234.4000, 2234.4000], abs=0.001
    )


def test_saver_overwrites_fraction_with_limit():
    sim = homes(
        2023,
        [
            [
                {
                    "age": 41,
                    "employment_income": {2023: 40200.001, "month:2023-01:12": 40200},
                    "savings_interest_income": 9000,
                    "dividend_income": 1570,
                },
                {"age": 39},
            ]
        ],
        married=True,
    )
    # The last entry reaches the limit. £37,700 x 20% less £252.
    assert sim.calculate("income_tax", 2023)[0] == pytest.approx(7288.0000, abs=0.001)


@pytest.mark.parametrize("branch", [False, True])
@pytest.mark.parametrize("when", [2020, "month:2020-01:12"])
def test_neighbour_pay_edit(when, branch):
    original = homes(
        2020,
        [
            [adult({when: 140000.01}, 40000.01), child()],
            [{"age": 40, "employment_income": 30000}],
            [adult({when: 149999.99}, 49999.98), child()],
            [adult({when: 140000.02}, 40000.01), child()],
        ],
    )
    sim = original.get_branch("edit") if branch else original
    sim.set_input(
        "employment_income", 2020, [140000.01, 0, 31000, 149999.99, 0, 140000.01, 0]
    )
    # Reg 15 allows three £500 quarters at £100,000, none a penny over.
    assert sim.calculate(TOP_UP, 2020, map_to="benunit").tolist() == [
        1500.0000,
        0.0000,
        0.0000,
        1500.0000,
    ]


@pytest.mark.parametrize("branch", [False, True])
def test_partner_pay_copy(branch):
    original = homes(
        2020, [[adult(140000.01, 40000.01), adult(30000, age=33), child()]]
    )
    sim = original.get_branch("couple") if branch else original
    # The partner keeps £680 of £1,000 after 20% tax and 12% NI.
    assert sim.calculate("marginal_tax_rate", 2020)[1] == pytest.approx(
        0.3200, abs=0.0001
    )


@pytest.mark.parametrize("year", range(2023, 2027))
@pytest.mark.parametrize("months", [False, True])
def test_fractional_saver_entries(year, months):
    when = f"month:{year}-01:12" if months else year
    cases = [
        (40200, 9000.001, 1570, 0, 0),
        (41197.92, 8002.085, 1570, 0, 0),
        (40200, 9000, 1570.001, 0, 0),
        (40200.0005, 9000.0005, 1570, 0, 0),
        (41200, 9000, 1570, 999.999, 0),
        (41200, 9000, 1570, 0, 999.999),
        (40200.000001, 9000, 1570, 0, 0),
        (40200, 9000, 1570, 0, 0),
    ]
    sim = homes(
        year,
        [
            [
                {
                    "age": 40,
                    "employment_income": {when: pay},
                    "savings_interest_income": {when: interest},
                    "dividend_income": {when: dividends},
                    "employment_expenses": {when: expenses},
                    "employee_pension_contributions": {when: pension},
                },
                {"age": 38},
            ]
            for pay, interest, dividends, expenses, pension in cases
        ],
        married=True,
    )
    # Above £38,200, tax 20% of £37,200 (£36,700 in 2023) plus
    # 20% of the excess. At equality deduct £252 from £7,540.
    base = 7340.0000 if year == 2023 else 7440.0000
    expected = [base + 0.0002, base + 0.0010] + [base + 0.0002] * 4
    assert sim.calculate("income_tax", year)[::2] == pytest.approx(
        expected + [base, 7288.0000], abs=0.001
    )
