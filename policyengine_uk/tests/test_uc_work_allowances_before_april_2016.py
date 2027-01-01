"""Universal Credit work allowances in 2015-16 (issue #3493).

UC Regs 2013 reg. 22 as in force on 15 April 2015: the highest applicable of
111 (no child), 734 or, for joint claimants, 536 (with a child) and 647
(limited capability for work) a month; with a housing costs element 111, 263 or
222, and 192. SI 2015/1649 replaced the table from 11 April 2016.

By hand: a lone parent with net earnings of 11,247.20 and no rent keeps
734 x 12 = 8,808 and loses 65% of 2,439.20 = 1,585.48. A single person with
5,000 keeps 1,332 and loses 65% of 3,668 = 2,384.20.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

ALLOWANCE = "uc_work_allowance"
REGIONS = ["LONDON", "WALES", "SCOTLAND"]
NORTHERN_IRELAND = ["NORTHERN_IRELAND"]


def allowance(year, adults, children, limited, housing):
    """The monthly work allowance."""
    if year == 2015:
        amounts = [111]
        if children and housing:
            amounts.append(222 if adults == 2 else 263)
        elif children:
            amounts.append(536 if adults == 2 else 734)
        if limited:
            amounts.append(192 if housing else 647)
        return max(amounts)
    if not (children or limited):
        return 0
    lower, higher = {2016: (192, 397), 2020: (292, 512), 2025: (411, 684)}[year]
    return lower if housing else higher


def simulate(families, year, reform=None, regions=REGIONS):
    """Each family is (adults, children, which adult is limited, rent, pay)."""
    people, benunits, households = {}, {}, {}
    for i, (adults, children, limited, rent, pay) in enumerate(families):
        members = [f"a{i}_{j}" for j in range(adults)]
        for j, name in enumerate(members):
            people[name] = {
                "age": {year: 35},
                "employment_income": {year: pay if j == 0 else 0},
                "uc_limited_capability_for_work": {year: limited == j},
            }
        for j in range(children):
            people[f"c{i}_{j}"] = {"age": {year: 5 + j}}
            members.append(f"c{i}_{j}")
        # Another family in the home, with a child, changes nothing.
        other = [f"o{i}", f"oc{i}"]
        people[other[0]] = {"age": {year: 30}}
        people[other[1]] = {"age": {year: 2}}
        benunits[f"b{i}"] = {"members": members, "would_claim_uc": {year: True}}
        benunits[f"ob{i}"] = {"members": other, "would_claim_uc": {year: False}}
        households[f"h{i}"] = {
            "members": [*members, *other],
            "region": {year: regions[i % len(regions)]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: rent},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


@pytest.mark.parametrize("year", [2015, 2016, 2020, 2025])
def test_every_group(year):
    families = [
        (adults, children, limited, rent, 0)
        for adults in (1, 2)
        for children in (0, 1, 2)
        for limited in ([None, 0] if adults == 1 else [None, 0, 1])
        for rent in (0, 6_000)
    ]
    paid = simulate(families, year).calculate(ALLOWANCE, year)[::2]
    expected = [
        12 * allowance(year, adults, children, limited is not None, rent > 0)
        for adults, children, limited, rent, _ in families
    ]
    np.testing.assert_allclose(paid, expected, atol=0.01)


def test_two_awards_by_hand():
    families = [(1, 1, None, 0, 12_000), (1, 0, None, 0, 5_000)]
    simulation = simulate(families, 2015)
    reduction = simulation.calculate("uc_income_reduction", 2015)[::2]
    np.testing.assert_allclose(reduction, [1_585.48, 2_384.20], atol=0.01)
    award = simulation.calculate("universal_credit", 2015)[::2]
    np.testing.assert_allclose(award, [5_553.32, 1_429.64], atol=0.01)


@pytest.mark.parametrize("pay,expected", [(1_332, 0), (1_333, 0.65), (0, 0)])
def test_a_single_person_at_the_allowance(pay, expected):
    simulation = simulate([(1, 0, None, 0, pay)], 2015)
    reduction = simulation.calculate("uc_income_reduction", 2015)[0]
    assert reduction == pytest.approx(expected, abs=0.001)


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    families=st.lists(
        st.tuples(
            st.integers(1, 2),
            st.integers(0, 3),
            st.sampled_from([None, None, 0, 1]),
            st.sampled_from([0, 3_000, 9_000]),
            st.sampled_from([0, 4_000, 12_000]),
        ),
        min_size=15,
        max_size=30,
    ),
    year=st.sampled_from([2015, 2015, 2016]),
)
def test_drawn_families(families, year):
    simulation = simulate(families, year)
    paid = simulation.calculate(ALLOWANCE, year)[::2]
    expected = [
        12
        * allowance(
            year, adults, children, limited is not None and limited < adults, rent > 0
        )
        for adults, children, limited, rent, _ in families
    ]
    np.testing.assert_allclose(paid, expected, atol=0.01)


def test_a_reform_of_one_group():
    path = (
        "gov.dwp.universal_credit.means_test.work_allowance_before_april_2016"
        ".without_housing.single_with_children"
    )
    families = [(1, 1, None, 0, 0), (2, 1, None, 0, 0)]
    simulation = simulate(families, 2015, {path: {"2015": 800}})
    paid = simulation.calculate(ALLOWANCE, 2015)[::2]
    np.testing.assert_allclose(paid, [9_600, 6_432], atol=0.01)


def test_ending_one_groups_allowance_leaves_the_others():
    path = (
        "gov.dwp.universal_credit.means_test.work_allowance_before_april_2016"
        ".without_housing.single_without_children"
    )
    families = [(1, 0, None, 0, 5_000), (1, 1, None, 0, 12_000)]
    simulation = simulate(families, 2015, {path: {"2015": 0}})
    paid = simulation.calculate(ALLOWANCE, 2015)[::2]
    np.testing.assert_allclose(paid, [0, 8_808], atol=0.01)
    award = simulation.calculate("universal_credit", 2015)[::2]
    # Without an allowance the single person loses 65% of 5,000 = 3,250.
    np.testing.assert_allclose(award, [563.84, 5_553.32], atol=0.01)


def test_northern_ireland_has_the_amounts_from_april_2016():
    """Universal Credit began there on 27 September 2017, so nothing is paid
    in 2015-16. A reform that starts it earlier uses the later amounts."""
    families = [
        (1, 0, None, 0, 5_000),
        (1, 1, None, 0, 12_000),
        (2, 1, None, 6_000, 0),
        (2, 0, 1, 0, 0),
        (2, 0, None, 0, 0),
    ]
    before = simulate(families, 2015, regions=NORTHERN_IRELAND)
    assert not before.calculate("universal_credit", 2015).any()
    reform = {
        "gov.dwp.universal_credit.in_operation_in_northern_ireland": {"2015": True}
    }
    simulation = simulate(families, 2015, reform, regions=NORTHERN_IRELAND)
    paid = simulation.calculate(ALLOWANCE, 2015)[::2]
    np.testing.assert_allclose(paid, [0, 397 * 12, 192 * 12, 397 * 12, 0], atol=0.01)
    award = simulation.calculate("universal_credit", 2015)[:4:2]
    # The two awards of #3493 before Great Britain's table came in.
    np.testing.assert_allclose(award, [563.84, 2_924.72], atol=0.01)


def test_a_home_in_northern_ireland_beside_one_in_great_britain():
    families = [(1, 0, None, 0, 5_000)] * 2
    simulation = simulate(families, 2015, regions=["NORTHERN_IRELAND", "LONDON"])
    award = simulation.calculate("universal_credit", 2015)[::2]
    np.testing.assert_allclose(award, [0, 1_429.64], atol=0.001)
