"""Scotland's Young Carer Grant (issue #3442).

SSI 2019/324: regulation 4 (aged 16 to 18; under 20 from 16 November 2025),
regulation 5 (208 hours over 13 weeks, 16 a week), regulation 6 (a cared-for
person with a qualifying disability benefit), regulation 7 (carer benefit
receipt and claims) and regulation 12 (the amount).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

AMOUNT = {
    2019: 300,
    2020: 305.10,
    2021: 308.15,
    2022: 326.65,
    2023: 359.65,
    2024: 383.75,
    2025: 390.25,
    2026: 405.10,
}


def simulate(year, households, region="SCOTLAND", reform=None):
    """Each household is one family: a list of people's inputs."""
    people, benunits, groups = {}, {}, {}
    for h, members in enumerate(households):
        names = [f"h{h}p{i}" for i in range(len(members))]
        for name, member in zip(names, members):
            people[name] = {key: {year: value} for key, value in member.items()}
        benunits[f"b{h}"] = {"members": names}
        groups[f"h{h}"] = {"members": names, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": groups}
    return Simulation(situation=situation, reform=reform)


def grants(year, people, **options):
    """The grant to each person, each living alone."""
    simulation = simulate(year, [[person] for person in people], **options)
    return simulation.calculate("young_carer_grant", year)


def carer(age=17, hours=20, **inputs):
    return {"age": age, "care_hours": hours, **inputs}


@pytest.mark.parametrize("year", sorted(AMOUNT))
def test_exact_ages_in_each_year(year):
    people = [carer(age=age) for age in (0, 15, 16, 17, 18, 19, 20, 45)]
    at_nineteen = year >= 2025
    expected = np.array([0, 0, 1, 1, 1, at_nineteen, 0, 0]) * AMOUNT[year]
    np.testing.assert_allclose(grants(year, people), expected, atol=0.01)


@pytest.mark.parametrize("year", [2015, 2018])
def test_nothing_before_the_grant(year):
    np.testing.assert_allclose(grants(year, [carer()]), [0])


def test_exact_hours():
    people = [carer(hours=hours) for hours in (-5, 0, 15.99, 16, 34.99)]
    expected = [0, 0, 0, 359.65, 359.65]
    np.testing.assert_allclose(grants(2023, people), expected, atol=0.01)


@pytest.mark.parametrize("year", [2019, 2023, 2024, 2025, 2026])
def test_not_with_a_carer_benefit(year):
    # 35 hours brings Carer's Allowance or, from 2025-26, Carer Support Payment.
    # Someone who doesn't claim that can have the grant.
    people = [
        carer(hours=35, would_claim_carers_allowance=True),
        carer(hours=35, would_claim_carers_allowance=False),
        carer(hours=20, would_claim_carers_allowance=True),
    ]
    simulation = simulate(year, [[person] for person in people])
    benefits = simulation.calculate("carers_allowance", year) + simulation.calculate(
        "carer_support_payment", year
    )
    assert (benefits > 0).tolist() == [True, False, False]
    result = simulation.calculate("young_carer_grant", year)
    np.testing.assert_allclose(result, [0, AMOUNT[year], AMOUNT[year]], atol=0.01)


@pytest.mark.parametrize("year", [2023, 2026])
def test_not_with_a_carer_benefit_that_another_benefit_overlaps(year):
    # Regulation 7(2). Maternity Allowance above the carer benefit takes that
    # benefit to £0, but the carer has claimed it and is entitled to it.
    people = [
        carer(18, 35, maternity_allowance=9_000, would_claim_carers_allowance=claims)
        for claims in (True, False)
    ]
    np.testing.assert_allclose(grants(year, people), [0, AMOUNT[year]], atol=0.01)


def test_the_cared_for_person_needs_a_disability_benefit():
    people = [
        carer(cares_for_severely_disabled_person=True),
        carer(cares_for_severely_disabled_person=False),
    ]
    np.testing.assert_allclose(grants(2023, people), [359.65, 0], atol=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_only_in_scotland(region):
    np.testing.assert_allclose(grants(2023, [carer()], region=region), [0])


def test_a_parents_income_and_care_do_not_matter():
    family = [{"age": 45, "employment_income": 90_000, "care_hours": 50}, carer()]
    result = simulate(2023, [family]).calculate("young_carer_grant", 2023)
    np.testing.assert_allclose(result, [0, 359.65], atol=0.01)


@pytest.mark.parametrize("year", [2019, 2023, 2026])
def test_the_household_gains_exactly_the_grant(year):
    # The other family has the same people, but the care does not qualify.
    parent = {"age": 45, "employment_income": 12_000}
    families = [
        [parent, carer(cares_for_severely_disabled_person=qualifies)]
        for qualifies in (True, False)
    ]
    simulation = simulate(year, families)
    for total in (
        "household_net_income",
        "household_benefits",
        "gov_spending",
        "hbai_benefits",
        "hbai_household_net_income",
    ):
        with_grant, without = simulation.calculate(total, year)
        assert with_grant - without == pytest.approx(AMOUNT[year], abs=0.02), total


def test_reforms():
    path = "gov.social_security_scotland.young_carer_grant"
    result = grants(2023, [carer()], reform={f"{path}.amount": {"2023": 1_000}})
    np.testing.assert_allclose(result, [1_000])
    reform = {f"{path}.minimum_weekly_hours": {"2023": 21}}
    np.testing.assert_allclose(grants(2023, [carer()], reform=reform), [0])


@pytest.mark.parametrize("year", [2019, 2022, 2025, 2026])
def test_drawn_people(year):
    rng = np.random.default_rng(year)
    ages = rng.integers(10, 25, 150)
    hours = rng.choice([0, 10, 15.5, 16, 25, 34], 150)
    qualifies = rng.random(150) < 0.7
    people = [
        carer(int(a), float(h), cares_for_severely_disabled_person=bool(q))
        for a, h, q in zip(ages, hours, qualifies)
    ]
    limit = 20 if year >= 2025 else 19
    expected = (ages >= 16) & (ages < limit) & (hours >= 16) & qualifies
    np.testing.assert_allclose(grants(year, people), expected * AMOUNT[year], atol=0.01)


@pytest.mark.parametrize("year", [2023, 2026])
def test_other_households_entitlement_input(year):
    people = {
        "paid": {"age": {year: 18}, "care_hours": {year: 35}},
        "overlap": {
            "age": {year: 18},
            "care_hours": {year: 35},
            "maternity_allowance": {year: 9_000},
        },
        "eligible": {"age": {year: 18}, "care_hours": {year: 34}},
        "pensioner": {
            "age": {year: 68},
            "state_pension": {year: 12_000},
            "is_entitled_to_carer_benefit": {year: True},
        },
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {name: {"members": [name]} for name in people},
            "households": {
                name: {
                    "members": [name],
                    "region": {
                        year: "NORTHERN_IRELAND" if name == "pensioner" else "SCOTLAND"
                    },
                }
                for name in people
            },
        }
    )
    np.testing.assert_allclose(
        simulation.calculate("young_carer_grant", year),
        [0, 0, AMOUNT[year], 0],
        atol=0.01,
    )


@pytest.mark.parametrize(
    "same, older_hours, expected",
    [
        (True, 16, [0, 405.10]),
        (False, 16, [405.10, 405.10]),
        (True, 15, [405.10, 0]),
    ],
)
def test_partners_competing_for_one_grant(same, older_hours, expected):
    simulation = simulate(2026, [[carer(18, 16), carer(19, older_hours)]])
    simulation.set_input(
        "partners_care_for_same_severely_disabled_person", 2026, [same]
    )
    np.testing.assert_allclose(
        simulation.calculate("young_carer_grant", 2026), expected, atol=0.01
    )


@pytest.mark.parametrize(
    "families, expected",
    [
        # The third carer, aged 19, can care for both people for eight hours each
        # a week. If they apply first, regulation 7(4) bars both partners.
        ([[18, 18], [19]], [0, 0, 405.10]),
        ([[18, 18], [17]], [405.10, 0, 0]),
        ([[18, 18], [18, 18]], [405.10, 0, 0, 0]),
        # Too few hours, or too old, for a grant of their own.
        ([[18, 18], [(19, 15)]], [405.10, 405.10, 0]),
        ([[18, 18], [45]], [405.10, 405.10, 0]),
        # Only one partner can get a grant.
        ([[18, (19, 15)], [17]], [405.10, 0, 0]),
    ],
)
def test_partners_with_another_carer_in_the_home(families, expected):
    people, benunits = {}, {}
    for f, members in enumerate(families):
        names = [f"f{f}p{i}" for i in range(len(members))]
        for name, member in zip(names, members):
            age, hours = member if isinstance(member, tuple) else (member, 16)
            people[name] = {"age": {2026: age}, "care_hours": {2026: hours}}
        benunits[f"b{f}"] = {
            "members": names,
            "partners_care_for_same_severely_disabled_person": {2026: False},
        }
    home = {"members": list(people), "region": {2026: "SCOTLAND"}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": {"home": home}}
    )
    np.testing.assert_allclose(
        simulation.calculate("young_carer_grant", 2026), expected, atol=0.01
    )


@pytest.mark.parametrize(
    "year, ages, amount",
    [(2019, [18.95, 18.96, 18.98], 300), (2025, [19.88, 19.89, 19.95], 390.25)],
)
def test_age_at_first_application_date(year, ages, amount):
    # From 6 October, 0.05 years exceeds 15 days and 0.12 exceeds 41.
    np.testing.assert_allclose(
        grants(year, [carer(age) for age in ages]), [amount, 0, 0], atol=0.01
    )


def test_care_must_span_ten_weeks():
    # 26 hours in eight weeks and none in five still averages 16.
    people = [
        carer(hours=16, young_carer_grant_care_weeks=weeks) for weeks in (8, 9, 10, 13)
    ]
    people.append(carer(hours=16))
    np.testing.assert_allclose(
        grants(2026, people), [0, 0, 405.10, 405.10, 405.10], atol=0.01
    )


def test_timed_carer_benefits_and_claims():
    # One week paid before the qualifying period alone does not bar a grant.
    people = [
        carer(
            19, 16, carer_support_payment=86.45, young_carer_grant_carer_benefit_bar=s
        )
        for s in ("CLEAR", "RECEIPT", "UNKNOWN")
    ]
    people.append(carer(19, 16, young_carer_grant_carer_benefit_bar="CLAIM"))
    people.append(carer(19, 16))
    np.testing.assert_allclose(
        grants(2026, people), [405.10, 0, 0, 0, 405.10], atol=0.01
    )


@pytest.mark.parametrize(
    "last_year, payment, expected",
    [("CLEAR", 4_495.40, 0), ("RECEIPT", 0, 405.10), ("CLAIM", 0, 405.10)],
)
def test_last_years_answer_does_not_decide_this_years_grant(
    last_year, payment, expected
):
    # Regulation 7 asks about the 13 weeks before this year's application. £4,495.40
    # is 52 weeks of Carer Support Payment at £86.45.
    person = {
        "age": {2025: 17, 2026: 18},
        "care_hours": {2025: 20, 2026: 40 if payment else 20},
        "cares_for_severely_disabled_person": {2025: True, 2026: True},
        "carer_support_payment": {2025: 0, 2026: payment},
        "young_carer_grant_carer_benefit_bar": {2025: last_year},
    }
    simulation = Simulation(
        situation={
            "people": {"carer": person},
            "benunits": {"family": {"members": ["carer"]}},
            "households": {
                "home": {
                    "members": ["carer"],
                    "region": {2025: "SCOTLAND", 2026: "SCOTLAND"},
                }
            },
        }
    )
    first = simulation.calculate("young_carer_grant", 2025)[0]
    assert first == pytest.approx(390.25 if last_year == "CLEAR" else 0, abs=0.01)
    second = simulation.calculate("young_carer_grant", 2026)[0]
    assert second == pytest.approx(expected, abs=0.01)


def test_last_years_weeks_of_care_do_not_decide_this_years_grant():
    # Regulation 5(2)(b): the 13 weeks before each application are its own.
    person = {
        "age": {2025: 17, 2026: 18},
        "care_hours": {2025: 21, 2026: 21},
        "young_carer_grant_care_weeks": {2025: 9},
    }
    simulation = Simulation(
        situation={
            "people": {"carer": person},
            "benunits": {"family": {"members": ["carer"]}},
            "households": {
                "home": {
                    "members": ["carer"],
                    "region": {2025: "SCOTLAND", 2026: "SCOTLAND"},
                }
            },
        }
    )
    grants = [simulation.calculate("young_carer_grant", y)[0] for y in (2025, 2026)]
    assert grants == pytest.approx([0, 405.10], abs=0.01)


@pytest.mark.parametrize("ordinary", [6_000, 16_000])
def test_saved_grant_with_disregard_reported(ordinary):
    simulation = simulate(2026, [[carer(19, 16)], [carer(19, 16)]])
    simulation.set_input("savings", 2026, [ordinary, ordinary + 405.10])
    simulation.set_input("uc_reported_capital", 2026, [-1, ordinary])
    np.testing.assert_allclose(
        simulation.calculate("uc_assessable_capital", 2026), [ordinary, ordinary]
    )
    before, retained = simulation.calculate("universal_credit", 2026)
    assert retained == pytest.approx(before, abs=0.01)
