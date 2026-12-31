"""Northern Ireland's payment that makes up a benefit cap reduction.

SR 2016/178 regs. 4 and 4A (Housing Benefit) and SR 2025/60 regs. 18 and 19
(Universal Credit): the reduction made, for a person who lives with a child or
young person they are responsible for.

By hand for a lone parent of four aged 3 to 6 with council rent of 7,800:

- 2025-26: Universal Credit (400.14 + 2 x 292.81) x 12 + 7,800 = 19,629.12;
  Child Benefit (26.05 + 3 x 17.25) x 52 = 4,045.60; together 23,674.72, which
  is 1,654.72 above 22,020.
- 2026-27, with no two-child limit: (424.90 + 4 x 303.94) x 12 + 7,800 =
  27,487.92 and (27.05 + 3 x 17.90) x 52 = 4,199; 9,666.92 above 22,020.

And for a lone parent of five with council rent of 9,000 on Income Support,
Child Tax Credit and Housing Benefit in 2018-19: 3,801.20 + 14,445 + 3,926 +
9,000 = 31,172.20, over 20,000 by more than the 9,000 - 26 = 8,974 that the cap
can take. In 2022-23, when a child aged 4 falls under the two-child limit:
3,801.20 + (545 + 4 x 2,935 = 12,285) + 4,139.20 + 9,000 = 29,225.40, so 8,974
again. In 2024-25: 3,801.20 + 14,365 + 4,856.80 + 9,000 = 32,023 against
22,020, so 8,974 again.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

PAYMENT = "northern_ireland_benefit_cap_payment"
CONTINUING = "meets_northern_ireland_benefit_cap_payment_continuing_claimant_condition"
ON_UC = dict(adults=[35], children=[3, 4, 5, 6], rent=7_800, uc=True)
ON_HB = dict(adults=[35], children=[4, 9, 10, 11, 12], rent=9_000, uc=False)
SINGLE_ON_UC = dict(adults=[35], children=[], rent=20_000, uc=True)
SINGLE_ON_HB = dict(adults=[35], children=[], rent=20_000, uc=False)


def situation(year, units):
    """Made-up families, each in a council home of its own."""
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        members = [f"a{i}_{j}" for j in range(len(unit["adults"]))]
        for name, age in zip(members, unit["adults"]):
            people[name] = {"age": {year: age}}
        people[members[0]]["employment_income"] = {year: unit.get("earnings", 0)}
        if not unit["uc"]:
            people[members[0]].update(
                {
                    "income_support_reported": {year: 3_801.20},
                    "child_tax_credit_reported": {year: 1},
                    "housing_benefit_reported": {year: 1},
                }
            )
        for j, age in enumerate(unit["children"]):
            people[f"c{i}_{j}"] = {"age": {year: age}}
            members.append(f"c{i}_{j}")
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_uc": {year: unit["uc"]},
            CONTINUING: {year: unit.get("continuing", False)},
        }
        households[f"h{i}"] = {
            "members": members,
            "region": {year: unit.get("region", "NORTHERN_IRELAND")},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: unit["rent"]},
        }
    return {"people": people, "benunits": benunits, "households": households}


@pytest.mark.parametrize(
    "year,universal_credit,housing_benefit,continuing",
    [
        (2015, 0, 0, 0),
        (2018, 0, 0, 8_974),
        (2020, 0, 0, 0),
        (2021, 0, 0, 0),
        (2022, 0, 8_974, 8_974),
        (2024, 0, 8_974, 8_974),
    ],
)
def test_payment_before_universal_credit_was_covered(
    year, universal_credit, housing_benefit, continuing
):
    units = [ON_UC, ON_HB, dict(ON_HB, continuing=True), SINGLE_ON_UC, SINGLE_ON_HB]
    simulation = Simulation(situation=situation(year, units))
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, year),
        [universal_credit, housing_benefit, continuing, 0, 0],
        atol=0.01,
    )
    if year >= 2017:
        assert (simulation.calculate("benefit_cap_reduction", year) > 0).all()


@pytest.mark.parametrize("year,payment", [(2025, 1_654.72), (2026, 9_666.92)])
def test_universal_credit_payment_and_totals(year, payment):
    units = [ON_UC, dict(ON_UC, region="WALES"), dict(ON_UC, region="SCOTLAND")]
    simulation = Simulation(situation=situation(year, [*units, SINGLE_ON_UC]))
    np.testing.assert_allclose(
        simulation.calculate("benefit_cap_reduction", year)[:3], payment, atol=0.01
    )
    np.testing.assert_allclose(
        simulation.calculate(PAYMENT, year), [payment, 0, 0, 0], atol=0.01
    )
    # Every total rises by exactly the payment when it is switched on.
    reform = Reform.from_dict(
        {
            "gov.dfc.welfare_supplementary_payment.benefit_cap.universal_credit": {
                str(year): False
            }
        },
        country_id="uk",
    )
    without = Simulation(situation=situation(year, [ON_UC]), reform=reform)
    for name in [
        "household_benefits",
        "gov_spending",
        "hbai_benefits",
        "pre_budget_change_household_benefits",
        "household_net_income",
        "hbai_household_net_income",
    ]:
        gain = (
            simulation.calculate(name, year, map_to="household")[0]
            - without.calculate(name, year, map_to="household")[0]
        )
        assert gain == pytest.approx(payment, abs=0.05), name


def test_a_fostered_child_brings_no_universal_credit_payment():
    """At any age, 16 included; the family's own child does."""
    fostered = [16, 10, 15, 16]
    units = [
        dict(adults=[35], children=[age], rent=30_000, uc=True) for age in fostered
    ]
    inputs = situation(2026, units)
    for i in range(3):
        inputs["people"][f"c{i}_0"]["is_looked_after_by_local_authority"] = {2026: True}
    simulation = Simulation(situation=inputs)
    assert (simulation.calculate("benefit_cap_reduction", 2026) > 0).all()
    payment = simulation.calculate(PAYMENT, 2026)
    np.testing.assert_array_equal(payment[:3], 0)
    assert payment[3] > 0


def test_a_placed_child_brings_the_housing_benefit_payment():
    """Fostered or placed for adoption, at every age. SR 2016/178 reg. 3(2)
    borrows the rule on who is responsible for a child (HB Regs 2006 reg. 20:
    the child normally lives with them), not the rule that keeps a placed
    child out of the claimant's household (reg. 21(3))."""
    fostered = "is_looked_after_by_local_authority"
    adopted = "is_placed_for_adoption"
    children = [(16, fostered), (15, fostered), (3, fostered), (3, adopted), (16, None)]
    units = [
        dict(adults=[35], children=[age], rent=30_000, uc=False) for age, _ in children
    ]
    inputs = situation(2023, [*units, SINGLE_ON_HB])
    for i, (_, placement) in enumerate(children):
        if placement:
            inputs["people"][f"c{i}_0"][placement] = {2023: True}
    simulation = Simulation(situation=inputs)
    reduction = simulation.calculate("housing_benefit_benefit_cap_reduction", 2023)
    assert (reduction > 0).all()
    payment = simulation.calculate(PAYMENT, 2023)
    np.testing.assert_allclose(payment[:5], reduction[:5], atol=0.01)
    assert payment[5] == 0


def test_a_child_with_benefits_of_their_own_brings_no_payment():
    """SR 2016/178 reg. 3(1) and HB Regs 2006 reg. 19(2): a person of 16 or
    over on Income Support or Universal Credit isn't a young person."""
    units = [dict(adults=[35], children=[16], rent=30_000, uc=False)] * 2
    inputs = situation(2023, units)
    inputs["people"]["c0_0"]["receives_benefits_in_own_right"] = {2023: True}
    simulation = Simulation(situation=inputs)
    assert (
        simulation.calculate("housing_benefit_benefit_cap_reduction", 2023) > 0
    ).all()
    payment = simulation.calculate(PAYMENT, 2023)
    assert payment[0] == 0
    assert payment[1] > 0


def test_payment_ends_after_2027_28():
    for year, paid in [(2027, True), (2028, False)]:
        simulation = Simulation(situation=situation(year, [ON_UC]))
        assert simulation.calculate("benefit_cap_reduction", year)[0] > 0
        assert (simulation.calculate(PAYMENT, year)[0] > 0) == paid


@pytest.mark.parametrize(
    "unit,award", [(ON_UC, "universal_credit"), (ON_HB, "housing_benefit")]
)
def test_payment_follows_the_award_paid_not_child_benefit_itself(unit, award):
    """A pound more Child Benefit takes a pound off the capped award, and the
    payment gives it back. With the award held, it doesn't move, which is how
    the aggregate impact check tells it from a copy of Child Benefit."""
    year = 2026 if award == "universal_credit" else 2023
    # The cap takes part of each award, so there is still some to lose.
    if award == "housing_benefit":
        unit = dict(unit, children=[9, 10], rent=15_000)

    def payment(extra, held=None):
        simulation = Simulation(situation=situation(year, [unit]))
        simulation.set_input("child_benefit", year, child_benefit + extra)
        if held is not None:
            simulation.set_input(award, year, held)
        return simulation.calculate(PAYMENT, year)[0], simulation.calculate(award, year)

    baseline = Simulation(situation=situation(year, [unit]))
    child_benefit = np.asarray(baseline.calculate("child_benefit", year))
    paid, held = payment(0)
    more, _ = payment(100)
    assert more - paid == pytest.approx(100, abs=0.02)
    fixed, _ = payment(100, held=np.asarray(held))
    assert fixed == pytest.approx(paid, abs=0.02)


def test_no_payment_when_a_reform_removes_the_cap():
    reform = Reform.from_dict(
        {"gov.dwp.benefit_cap.non_single.outside_london": {"2026": 1_000_000}},
        country_id="uk",
    )
    simulation = Simulation(situation=situation(2026, [ON_UC]), reform=reform)
    assert simulation.calculate(PAYMENT, 2026)[0] == 0


UNITS = st.fixed_dictionaries(
    {
        "adults": st.lists(st.integers(19, 80), min_size=1, max_size=2),
        "children": st.lists(st.integers(0, 16), max_size=6),
        "rent": st.sampled_from([0, 7_800, 20_000]),
        "earnings": st.sampled_from([-1_000, 0, 5_000, 30_000]),
        "uc": st.booleans(),
        "continuing": st.booleans(),
        "region": st.sampled_from(["NORTHERN_IRELAND", "NORTHERN_IRELAND", "LONDON"]),
    }
)


@settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    units=st.lists(UNITS, min_size=8, max_size=16),
    year=st.sampled_from([2019, 2021, 2023, 2025, 2027]),
)
def test_drawn_families(units, year):
    """The payment restores the capped award for a family with children, and
    nobody else gets one."""
    simulation = Simulation(situation=situation(year, units))
    payment = simulation.calculate(PAYMENT, year)
    housing_benefit = simulation.calculate(
        "housing_benefit_benefit_cap_reduction", year
    )
    universal_credit = simulation.calculate(
        "uc_benefit_cap_reduction_after_floor", year
    )
    for i, unit in enumerate(units):
        expected = 0
        if unit["region"] == "NORTHERN_IRELAND" and unit["children"]:
            if year >= 2022 or (year <= 2019 and unit["continuing"]):
                expected += housing_benefit[i]
            if year >= 2025:
                expected += universal_credit[i]
        assert payment[i] == pytest.approx(expected, abs=0.01)
