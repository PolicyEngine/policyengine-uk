"""Young Carer Grant in every year since it began (issue #3442).

SSI 2019/324: £300 once a year from 21 October 2019 (regulation 12) for carers
aged 16 to 18, and to 19 from 16 November 2025 (regulation 4), who gave 208
hours of care in 13 weeks (regulation 5) to someone with a qualifying disability
benefit (regulation 6) and get no Carer's Allowance or Carer Support Payment
(regulation 7).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

# As made, then SSI 2020/99, 2021/170, 2022/129, 2023/111, 2024/105, 2025/100, 2026/170.
AMOUNTS = {
    2015: 0,
    2018: 0,
    2019: 300,
    2020: 305.10,
    2021: 308.15,
    2022: 326.65,
    2023: 359.65,
    2024: 383.75,
    2025: 390.25,
    2026: 405.10,
}
GRANT = "gov.social_security_scotland.young_carer_grant"


def simulate(year, homes, region="SCOTLAND", reform=None):
    """``homes`` is a list of homes, each a list of families, each a list of
    people's inputs."""
    people, benunits, households = {}, {}, {}
    for h, families in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"h{h}f{f}p{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                people[name] = {key: {year: value} for key, value in person.items()}
            benunits[f"h{h}f{f}"] = {"members": names}
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def grants(year, homes, **options):
    return simulate(year, homes, **options).calculate("young_carer_grant", year)


@pytest.mark.parametrize("year", sorted(AMOUNTS))
def test_drawn_homes(year):
    rng = np.random.default_rng(year)
    homes, expected = [], []
    oldest = 19 if year >= 2025 else 18
    for _ in range(120):
        families = []
        for _ in range(rng.integers(1, 3)):
            family = [{"age": int(rng.integers(30, 60))}]
            expected.append(0)
            for _ in range(rng.integers(1, 4)):
                carer = {
                    "age": int(rng.integers(12, 23)),
                    "care_hours": float(rng.choice([0, 10, 15.99, 16, 20, 34])),
                    "cares_for_severely_disabled_person": bool(rng.random() < 0.8),
                    "another_carer_has_young_carer_grant": bool(rng.random() < 0.2),
                    "employment_income": float(rng.choice([0, 4_000])),
                }
                eligible = (
                    16 <= carer["age"] <= oldest
                    and carer["care_hours"] >= 16
                    and carer["cares_for_severely_disabled_person"]
                    and not carer["another_carer_has_young_carer_grant"]
                )
                expected.append(AMOUNTS[year] * eligible)
                family.append(carer)
            families.append(family)
        homes.append(families)
    np.testing.assert_allclose(grants(year, homes), expected, atol=0.01)


@pytest.mark.parametrize("year", [2019, 2024, 2026])
def test_not_with_a_carer_benefit(year):
    # 35 hours brings Carer's Allowance, or Carer Support Payment from 2025-26.
    # £20,000 of earnings is over either's limit, so the grant is due. Reported
    # receipt rules the grant out at any number of hours.
    homes = [
        [[{"age": 18, "care_hours": 35}]],
        [[{"age": 18, "care_hours": 35, "employment_income": 20_000}]],
        [[{"age": 18, "care_hours": 20, "carers_allowance_reported": 3_000}]],
    ]
    simulation = simulate(year, homes)
    benefit = simulation.calculate("carers_allowance", year) + simulation.calculate(
        "carer_support_payment", year
    )
    assert (benefit > 0).tolist() == [True, False, True]
    np.testing.assert_allclose(
        simulation.calculate("young_carer_grant", year),
        [0, AMOUNTS[year], 0],
        atol=0.01,
    )


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_only_in_scotland(region):
    homes = [[[{"age": 17, "care_hours": 20}]]]
    np.testing.assert_allclose(grants(2026, homes, region=region), 0)


def test_the_grant_reaches_income_once_and_moves_no_other_benefit():
    # A parent on Universal Credit with rent, and a 17-year-old at school.
    def home(hours):
        parent = {"age": 45, "employment_income": 9_000}
        carer = {"age": 17, "care_hours": hours, "current_education": "UPPER_SECONDARY"}
        return [[[parent, carer]]]

    with_grant, without = simulate(2026, home(20)), simulate(2026, home(0))
    for simulation in (with_grant, without):
        simulation.set_input("rent", 2026, np.array([6_000]))
    for name, change in {
        "young_carer_grant": 405.10,
        "household_benefits": 405.10,
        "household_net_income": 405.10,
        "hbai_household_net_income": 405.10,
        "gov_spending": 405.10,
        "universal_credit": 0,
        "council_tax_benefit": 0,
        "scottish_child_payment": 0,
        "household_tax": 0,
    }.items():
        difference = (
            with_grant.calculate(name, 2026).sum() - without.calculate(name, 2026).sum()
        )
        assert difference == pytest.approx(change, abs=0.02), name


def test_reforms():
    homes = [[[{"age": 15, "care_hours": 20}], [{"age": 17, "care_hours": 12}]]]
    reform = {f"{GRANT}.min_age": {"2026": 15}, f"{GRANT}.amount": {"2026": 500}}
    np.testing.assert_allclose(grants(2026, homes, reform=reform), [500, 0])
    # 12 hours a week is 156 in 13 weeks.
    reform = {f"{GRANT}.min_hours": {"2026": 156}}
    result = grants(2026, homes, reform=reform)
    np.testing.assert_allclose(result, [0, 405.10], atol=0.01)
    # Abolition.
    homes = [[[{"age": 17, "care_hours": 20}]]]
    reform = {f"{GRANT}.amount": {"2026": 0}}
    np.testing.assert_allclose(grants(2026, homes, reform=reform), 0)


def test_the_input_for_one_carer_leaves_other_homes_alone():
    carer = {"age": 17, "care_hours": 20}
    marked = {**carer, "another_carer_has_young_carer_grant": True}
    np.testing.assert_allclose(
        grants(2026, [[[carer]], [[marked]], [[carer]]]),
        [405.10, 0, 405.10],
        atol=0.01,
    )
