"""Universal Credit childcare rates and limits by date (issue #3494).

UC Regs 2013 regs 34 and 36: 70% of charges and at most 532.29 a month for one
child or 912.50 for more, until 11 April 2016 (SI 2015/1754 reg. 6); then 85%,
646.35 and 1,108.04, until 28 June 2023 (SI 2023/593; SR 2023/90 in Northern
Ireland); then 950.92 and 1,630.15. Of the twelve periods that run from the 6th
to the 5th and end in 2023-24, two end before 28 June.

By hand: 6,000 of charges in 2015-16 give 70% = 4,200. 20,000 for one child in
2023-24 give 2 x 646.35 + 10 x 950.92 = 10,801.90. 9,600 (800 a month) give 85%
= 680 a month, so 2 x 646.35 + 10 x 680 = 8,092.70.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

ELEMENT = "uc_childcare_element"
ROOT = "gov.dwp.universal_credit.elements.childcare."
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
# (months, share paid, limit for one child, limit for more) by year.
RULES = {
    2015: [(12, 0.70, 532.29, 912.50)],
    2016: [(12, 0.85, 646.35, 1_108.04)],
    2022: [(12, 0.85, 646.35, 1_108.04)],
    2023: [(2, 0.85, 646.35, 1_108.04), (10, 0.85, 950.92, 1_630.15)],
    2024: [(12, 0.85, 1_014.63, 1_739.37)],
}


def element(year, charges):
    """The element for one family's yearly charges, one for each child."""
    if not charges:
        return 0
    month = sum(max(charge, 0) for charge in charges) / 12
    return sum(
        months * min(share * month, one if len(charges) == 1 else more)
        for months, share, one, more in RULES[year]
    )


def simulate(families, year, reform=None):
    """Each family is (adults, charges for each child, region)."""
    people, benunits, households = {}, {}, {}
    for i, (adults, charges, region) in enumerate(families):
        members = [f"a{i}_{j}" for j in range(adults)]
        for name in members:
            people[name] = {"age": {year: 35}, "employment_income": {year: 9_000}}
        for j, charge in enumerate(charges):
            people[f"c{i}_{j}"] = {
                "age": {year: 3 + j},
                "childcare_expenses": {year: charge},
            }
            members.append(f"c{i}_{j}")
        # Another family in the home, whose childcare is its own.
        other = [f"o{i}", f"oc{i}"]
        people[other[0]] = {"age": {year: 30}}
        people[other[1]] = {"age": {year: 2}, "childcare_expenses": {year: 7_000}}
        for name, group in [(f"b{i}", members), (f"ob{i}", other)]:
            benunits[name] = {
                "members": group,
                "would_claim_uc": {year: True},
                "would_claim_uc_childcare": {year: True},
            }
        households[f"h{i}"] = {
            "members": [*members, *other],
            "region": {year: region},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


@pytest.mark.parametrize(
    "year,charge,expected",
    [(2015, 6_000, 4_200), (2023, 20_000, 10_801.90), (2023, 9_600, 8_092.70)],
)
def test_one_child_by_hand(year, charge, expected):
    families = [(1, [charge], region) for region in REGIONS]
    paid = simulate(families, year).calculate(ELEMENT, year)[::2]
    np.testing.assert_allclose(paid, expected, atol=0.01)


@pytest.mark.parametrize("year", list(RULES))
def test_each_limit(year):
    """Nothing, a loss, each limit exactly, a penny over it, and far above."""
    charges = [-100, 0, 1_000, 50_000]
    for _, share, one, more in RULES[year]:
        charges += [one * 12 / share, one * 12 / share + 0.01, more * 12 / share]
    families = [
        (adults, costs, "WALES")
        for charge in charges
        for adults in (1, 2)
        for costs in ([charge], [charge, 0], [charge / 3] * 3)
    ]
    paid = simulate(families, year).calculate(ELEMENT, year)[::2]
    expected = [element(year, costs) for _, costs, _ in families]
    np.testing.assert_allclose(paid, expected, atol=0.02)


@settings(
    max_examples=8,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    families=st.lists(
        st.tuples(
            st.integers(1, 2),
            st.lists(st.integers(0, 2_500_000).map(lambda x: x / 100), max_size=3),
            st.sampled_from(REGIONS),
        ),
        min_size=15,
        max_size=30,
    ),
    year=st.sampled_from([2015, 2022, 2023, 2023, 2024]),
)
def test_drawn_families(families, year):
    paid = simulate(families, year).calculate(ELEMENT, year)[::2]
    expected = [element(year, costs) for _, costs, _ in families]
    np.testing.assert_allclose(paid, expected, atol=0.02)


def test_a_reform_of_the_year_applies_all_year():
    reform = {ROOT + "cap.1": {"2023": 1_000}, ROOT + "coverage_rate": {"2023": 0.5}}
    families = [(1, [40_000], "LONDON"), (1, [6_000], "LONDON")]
    paid = simulate(families, 2023, reform).calculate(ELEMENT, 2023)[::2]
    np.testing.assert_allclose(paid, [12_000, 3_000], atol=0.01)


def test_higher_addition_for_a_disabled_child_in_2017_18():
    people = {
        "parent": {"age": {2017: 35}},
        "child": {"age": {2017: 8}, "is_blind": {2017: True}},
    }
    members = list(people)
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": members}},
            "households": {"home": {"members": members}},
        }
    )
    paid = simulation.calculate("uc_individual_severely_disabled_child_element", 2017)
    assert paid.sum() == pytest.approx(372.30 * 12, abs=0.01)


@pytest.mark.parametrize("year", [2015, 2016, 2022, 2025])
def test_scottish_council_tax_reduction_deducts_the_whole_cost(year):
    """The deduction undoes the share Universal Credit pays, 70% in 2015-16,
    so 3,000 of costs, below every limit, are deducted in full."""
    families = [(1, [3_000], "SCOTLAND")]
    deduction = simulate(families, year).calculate(
        "council_tax_reduction_working_age_childcare_deduction", year
    )[0]
    # Weekly charges are rounded to the penny: 57.69 x 52.
    assert deduction == pytest.approx(2_999.88, abs=0.01)
