"""War widow's pension reduces the carer benefits (#3426).

SI 1979/597 reg 6(1), reg 12 and Sch 1 para 4 deduct it from Carer's
Allowance. SSI 2023/302 reg 16(2) and (3) deduct it from Carer Support
Payment, which replaces Carer's Allowance in Scotland.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

# SSCBA 1992 Schedule 4 Part III para 4, 15 April each year.
WEEKLY_RATE = {
    2015: 62.10,
    2016: 62.10,
    2017: 62.70,
    2018: 64.60,
    2019: 66.15,
    2020: 67.25,
    2021: 67.60,
    2022: 69.70,
    2023: 76.75,
    2024: 81.90,
    2025: 83.30,
    2026: 86.45,
}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
CARER = {"age": 50, "care_hours": 40, "carers_allowance_reported": 1}


def paid(people, year, regions, reform=None):
    """Both carer benefits together, for people who each live alone."""
    names = [f"p{i}" for i in range(len(people))]
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {
                f"h{name}": {"members": [name], "region": {year: region}}
                for name, region in zip(names, regions)
            },
        },
        reform=reform,
    )
    total = simulation.calculate("carers_allowance", year) + simulation.calculate(
        "carer_support_payment", year
    )
    return simulation, list(total)


@pytest.mark.parametrize("year", sorted(WEEKLY_RATE))
def test_the_pension_comes_off_in_every_year_and_nation(year):
    full = WEEKLY_RATE[year] * 52
    # Nothing, a negative amount, part, exactly all, and more than all.
    pensions = [0, -100, 1_000, full, full + 1]
    left = [full, full, full - 1_000, 0, 0]
    people = [{**CARER, "war_widows_pension": p} for p in pensions for _ in REGIONS]
    _, total = paid(people, year, REGIONS * len(pensions))
    expected = [amount for amount in left for _ in REGIONS]
    assert total == pytest.approx(expected, abs=0.02)


def test_carer_in_the_issue_keeps_entitlement():
    people = [{**CARER, "war_widows_pension": pension} for pension in (3_000, 9_000)]
    simulation, total = paid(people, 2026, ["LONDON"] * 2)
    assert total == pytest.approx([1_495.40, 0], abs=0.02)
    assert simulation.calculate("is_entitled_to_carer_benefit", 2026).all()


def test_a_negative_input_does_not_offset_another_benefit():
    person = {**CARER, "war_widows_pension": -1_000, "incapacity_benefit": 3_000}
    _, total = paid([person] * 4, 2026, REGIONS)
    assert total == pytest.approx([1_495.40] * 4, abs=0.02)


def test_a_war_disablement_pension_does_not_reduce_it():
    people = [{**CARER, "afcs": 3_000}] * 4
    _, total = paid(people, 2026, REGIONS)
    assert total == pytest.approx([86.45 * 52] * 4, abs=0.02)


def test_a_reform_to_the_rate():
    reform = {"gov.dwp.carers_allowance.rate": {"2026": 100}}
    people = [{**CARER, "war_widows_pension": 3_000}]
    _, total = paid(people, 2026, ["LONDON"], reform=reform)
    assert total == pytest.approx([2_200], abs=0.02)


@settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(
    year=st.sampled_from(sorted(WEEKLY_RATE)),
    cases=st.lists(
        st.tuples(
            st.integers(0, 12_000), st.integers(0, 6_000), st.sampled_from(REGIONS)
        ),
        min_size=5,
        max_size=30,
    ),
)
def test_drawn_carers(year, cases):
    people = [
        {**CARER, "war_widows_pension": pension, "incapacity_benefit": other}
        for pension, other, _ in cases
    ]
    _, total = paid(people, year, [region for _, _, region in cases])
    full = WEEKLY_RATE[year] * 52
    expected = [max(full - pension - other, 0) for pension, other, _ in cases]
    assert total == pytest.approx(expected, abs=0.03)


@pytest.mark.parametrize(
    "region, programme",
    [
        ("LONDON", "gov.dwp.carers_allowance"),
        ("SCOTLAND", "gov.social_security_scotland.carer_support_payment"),
    ],
)
def test_a_reformed_list_can_name_a_familys_benefit(region, programme):
    # £1,000 of Child Benefit, entered for the family, comes off the carer.
    reform = {f"{programme}.overlapping_benefits": {"2026": ["child_benefit"]}}
    simulation = Simulation(
        situation={
            "people": {"p": {key: {2026: value} for key, value in CARER.items()}},
            "benunits": {"b": {"members": ["p"], "child_benefit": {2026: 1_000}}},
            "households": {"h": {"members": ["p"], "region": {2026: region}}},
        },
        reform=reform,
    )
    total = sum(
        simulation.calculate(name, 2026)[0]
        for name in ["carers_allowance", "carer_support_payment"]
    )
    assert total == pytest.approx(86.45 * 52 - 1_000, abs=0.01)
