"""Whose childcare costs Universal Credit pays (issue #3500).

UC Regs 2013 reg. 33(1)(a): a child, or a qualifying young person before the 1
September after their 16th birthday, for whom the claimant is responsible.
Reg. 4(6)(a): not one whom a local authority looks after. SR 2016/216 regs 34
and 4 say the same in Northern Ireland.

By hand in 2025-26: 85% of 6,000 is 5,100 for the family's own child of 3, and
nothing for a foster child of 3 or a dependant of 17.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

ELEMENT = "uc_childcare_element"
FOSTERED = "is_looked_after_by_local_authority"
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
YEAR = 2025


def simulate(families, year=YEAR):
    """Each family is (adults, [(facts, costs)] for each child, region)."""
    people, benunits, households = {}, {}, {}
    for i, (adults, children, region) in enumerate(families):
        members = [f"a{i}_{j}" for j in range(adults)]
        for name in members:
            people[name] = {"age": {year: 40}, "employment_income": {year: 12_000}}
        for j, (facts, costs) in enumerate(children):
            people[f"c{i}_{j}"] = {
                **{fact: {year: value} for fact, value in facts.items()},
                "childcare_expenses": {year: costs},
            }
            members.append(f"c{i}_{j}")
        people[f"o{i}"] = {"age": {year: 30}}
        people[f"oc{i}"] = {"age": {year: 3}, "childcare_expenses": {year: 1_000}}
        for name, group in [(f"b{i}", members), (f"ob{i}", [f"o{i}", f"oc{i}"])]:
            benunits[name] = {"members": group, "would_claim_uc": {year: True}}
        households[f"h{i}"] = {
            "members": [*members, f"o{i}", f"oc{i}"],
            "region": {year: region},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


@pytest.mark.parametrize("region", REGIONS)
def test_each_child(region):
    own = ({"age": 6}, 0)
    cases = [
        ([own, ({"age": 3}, 6_000)], 5_100),
        ([own, ({"age": 3, FOSTERED: True}, 6_000)], 0),
        ([({"age": 3, FOSTERED: True}, 6_000)], 0),
        ([own, ({"age": 3, FOSTERED: True}, 6_000), ({"age": 4}, 2_000)], 1_700),
        ([own, ({"age": 17}, 6_000)], 0),
        ([own, ({"age": 15}, 6_000)], 5_100),
        ([own, ({"age": 3}, -500)], 0),
        ([own], 0),
    ]
    families = [(adults, kids, region) for kids, _ in cases for adults in (1, 2)]
    paid = simulate(families).calculate(ELEMENT, YEAR)[::2]
    np.testing.assert_allclose(
        paid, [amount for _, amount in cases for _ in range(2)], atol=0.01
    )


def test_the_first_of_september_after_the_sixteenth_birthday():
    """Turning 16 on 31 August 2024 ends it on 1 September 2024, before
    2025-26. Turning 16 a day later ends it on 1 September 2025."""
    born = [(20080831, 0), (20080901, 5_100), (20090831, 5_100), (20090901, 5_100)]
    families = [
        (
            1,
            [
                ({"age": 6}, 0),
                ({"date_of_birth": day, "age": 17 if day < 20090101 else 16}, 6_000),
            ],
            "WALES",
        )
        for day, _ in born
    ]
    paid = simulate(families).calculate(ELEMENT, YEAR)[::2]
    np.testing.assert_allclose(paid, [amount for _, amount in born], atol=0.01)


def test_costs_entered_for_the_parent_still_count():
    simulation = simulate([(1, [({"age": 3}, 0)], "LONDON")])
    simulation.set_input("childcare_expenses", YEAR, [6_000, 0, 0, 0])
    assert simulation.calculate(ELEMENT, YEAR)[0] == pytest.approx(5_100, abs=0.01)


def test_scottish_council_tax_reduction_follows_the_element():
    """SSI 2021/249 reg. 78(3): nothing is deducted for a foster child."""
    fostered = {"age": 3, FOSTERED: True}
    families = [
        (1, [({"age": 6}, 0), (facts, 6_000)], "SCOTLAND")
        for facts in ({"age": 3}, fostered)
    ]
    simulation = simulate(families)
    deducted = simulation.calculate(
        "council_tax_reduction_working_age_childcare_deduction", YEAR
    )[::2]
    assert deducted[0] == pytest.approx(6_000, abs=1)
    assert deducted[1] == 0


CHILD = st.tuples(
    st.sampled_from(
        [{"age": a} for a in (0, 5, 12, 15, 17, 18)]
        + [{"age": a, FOSTERED: True} for a in (2, 15)]
    ),
    st.sampled_from([0, 1_000, 4_000]),
)


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    families=st.lists(
        st.tuples(
            st.integers(1, 2), st.lists(CHILD, max_size=3), st.sampled_from(REGIONS)
        ),
        min_size=15,
        max_size=30,
    ),
    year=st.sampled_from([2016, 2020, 2025]),
)
def test_drawn_families(families, year):
    paid = simulate(families, year).calculate(ELEMENT, year)[::2]
    expected = [
        0.85
        * sum(
            costs
            for facts, costs in children
            if facts["age"] < 16 and FOSTERED not in facts
        )
        for _, children, _ in families
    ]
    # 12,000 of costs never reaches the limit for two children, and one child
    # with 4,000 stays under the limit for one.
    np.testing.assert_allclose(paid, expected, atol=0.01)
